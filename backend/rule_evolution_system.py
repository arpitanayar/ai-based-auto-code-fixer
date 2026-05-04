import json
import os
import re
from collections import defaultdict, Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple, Any


class RuleAbstractionEngine:
    """Analyzes AI fixes to create abstract rules"""

    def __init__(self):
        self.pattern_cache = {}

    def abstract_fix_to_rule(self, original_code: str, fixed_code: str, language: str) -> Optional[Dict[str, Any]]:
        """
        Analyze the difference between original and AI-fixed code to create a rule.
        Returns a rule dict or None if abstraction fails.
        """
        if not original_code or not fixed_code or original_code == fixed_code:
            return None

        # Get the diff
        diff = self._get_code_diff(original_code, fixed_code)
        if not diff:
            return None

        # Try different abstraction strategies
        rule = None

        # Strategy 1: Simple string replacement
        rule = self._abstract_simple_replacement(diff, language)
        if rule:
            return rule

        # Strategy 2: Regex pattern matching
        rule = self._abstract_regex_pattern(diff, language)
        if rule:
            return rule

        # Strategy 3: AST-based abstraction (for Python)
        if language == "python":
            rule = self._abstract_python_ast(diff, original_code, fixed_code)
            if rule:
                return rule

        return None

    def _get_code_diff(self, original: str, fixed: str) -> List[Tuple[str, str]]:
        """Get line-by-line differences between original and fixed code"""
        original_lines = original.splitlines()
        fixed_lines = fixed.splitlines()

        matcher = SequenceMatcher(None, original_lines, fixed_lines)
        diff = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'replace':
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    if i < len(original_lines) and j < len(fixed_lines):
                        diff.append((original_lines[i], fixed_lines[j]))

        return diff

    def _abstract_simple_replacement(self, diff: List[Tuple[str, str]], language: str) -> Optional[Dict[str, Any]]:
        """Create simple string replacement rules"""
        if len(diff) != 1:
            return None

        original_line, fixed_line = diff[0]

        # Only handle simple cases
        if len(original_line) > 200 or len(fixed_line) > 200:
            return None

        # Skip if lines are too different
        similarity = SequenceMatcher(None, original_line, fixed_line).ratio()
        if similarity < 0.5:
            return None

        return {
            "type": "string_replacement",
            "pattern": original_line.strip(),
            "replacement": fixed_line.strip(),
            "language": language,
            "category": self._categorize_fix(original_line, fixed_line, language),
            "confidence": similarity,
            "source": "ai_abstraction",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

    def _abstract_regex_pattern(self, diff: List[Tuple[str, str]], language: str) -> Optional[Dict[str, Any]]:
        """Create regex-based rules from multiple similar fixes"""
        if len(diff) < 1:
            return None

        # Look for common patterns in the diffs
        patterns = []
        for original, fixed in diff:
            pattern = self._extract_pattern(original, fixed)
            if pattern:
                patterns.append(pattern)

        if not patterns:
            return None

        # Find the most common pattern
        pattern_counts = Counter(patterns)
        most_common = pattern_counts.most_common(1)[0]

        if most_common[1] < 2:  # Need at least 2 occurrences
            return None

        pattern, replacement = most_common[0]

        return {
            "type": "regex_replacement",
            "pattern": pattern,
            "replacement": replacement,
            "language": language,
            "category": "pattern_based",
            "confidence": min(0.8, most_common[1] / len(diff)),
            "source": "ai_abstraction",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

    def _extract_pattern(self, original: str, fixed: str) -> Optional[Tuple[str, str]]:
        """Extract regex pattern from a single fix"""
        # Simple pattern extraction - look for common transformations
        original = original.strip()
        fixed = fixed.strip()

        # Missing semicolon in C++/JS
        if original.endswith(('int', 'return', 'cout', 'console.log')) and fixed.endswith(';'):
            return (r'\b(int|return|cout|console\.log)\b(?!;)', r'\1;')

        # Missing colon in Python
        if re.match(r'^(def|class|if|for|while)\b', original) and not original.endswith(':') and fixed.endswith(':'):
            return (r'^(def|class|if|for|while)\b(?!:)', r'\1:')

        # Print statement without parentheses
        if re.match(r'^print\s+[^(]', original) and re.match(r'^print\s*\(', fixed):
            return (r'^print\s+(.+)$', r'print(\1)')

        return None

    def _abstract_python_ast(self, diff: List[Tuple[str, str]], original_code: str, fixed_code: str) -> Optional[Dict[str, Any]]:
        """Use AST analysis for Python-specific abstractions"""
        try:
            import ast

            # Parse both codes
            original_ast = ast.parse(original_code)
            fixed_ast = ast.parse(fixed_code)

            # Look for common AST transformations
            # This is a simplified version - could be expanded significantly

            return None  # Placeholder for now

        except SyntaxError:
            return None

    def _categorize_fix(self, original: str, fixed: str, language: str) -> str:
        """Categorize the type of fix"""
        if language == "python":
            if "print(" in fixed and "print " in original:
                return "print_syntax"
            if ":" in fixed and ":" not in original:
                return "missing_colon"
            return "python_syntax"

        elif language == "cpp":
            if ";" in fixed and ";" not in original:
                return "missing_semicolon"
            if "#include" in fixed and "#include" not in original:
                return "missing_include"
            return "cpp_syntax"

        elif language == "javascript":
            if ";" in fixed and ";" not in original:
                return "missing_semicolon"
            return "javascript_syntax"

        return "general_syntax"


class RuleProposalEngine:
    """Analyzes fix history to propose new rules"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.abstraction_engine = RuleAbstractionEngine()

    def analyze_history_for_rules(self) -> List[Dict[str, Any]]:
        """Analyze AI fix history to find patterns that should become rules"""
        abstracted_rules = self._get_abstracted_rules()

        # Group rules by language and error pattern
        patterns_by_lang = defaultdict(list)

        for rule in abstracted_rules:
            language = rule['language']
            patterns_by_lang[language].append(rule)

        # Find patterns that occur 3+ times
        proposed_rules = []

        for language, rules in patterns_by_lang.items():
            # Group similar rules
            rule_groups = self._group_similar_rules(rules)

            for group in rule_groups:
                if len(group) >= 3:  # Threshold for rule creation
                    # Create a generalized rule from the group
                    generalized_rule = self._generalize_rule_group(group)
                    if generalized_rule:
                        proposed_rules.append(generalized_rule)

        return proposed_rules

    def _get_abstracted_rules(self) -> List[Dict[str, Any]]:
        """Get abstracted rules from the JSONL file"""
        abstracted_rules_file = os.path.join(os.path.dirname(self.db_path), "abstracted_rules.jsonl")

        rules = []
        try:
            if os.path.exists(abstracted_rules_file):
                with open(abstracted_rules_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                rule = json.loads(line)
                                rules.append(rule)
                            except json.JSONDecodeError:
                                continue
        except Exception as e:
            print(f"Error reading abstracted rules: {e}")

        return rules

    def _group_similar_rules(self, rules: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Group similar rules together"""
        groups = []

        for rule in rules:
            found_group = False
            for group in groups:
                if self._rules_are_similar(rule, group[0]):
                    group.append(rule)
                    found_group = True
                    break

            if not found_group:
                groups.append([rule])

        return groups

    def _rules_are_similar(self, rule1: Dict[str, Any], rule2: Dict[str, Any]) -> bool:
        """Check if two rules are similar"""
        if rule1['language'] != rule2['language']:
            return False

        if rule1['category'] != rule2['category']:
            return False

        # For string replacement rules, check pattern similarity
        if rule1.get('type') == 'string_replacement' and rule2.get('type') == 'string_replacement':
            similarity = SequenceMatcher(None, rule1['pattern'], rule2['pattern']).ratio()
            return similarity > 0.8

        # For regex rules, check pattern similarity
        if rule1.get('type') == 'regex_replacement' and rule2.get('type') == 'regex_replacement':
            similarity = SequenceMatcher(None, rule1['pattern'], rule2['pattern']).ratio()
            return similarity > 0.7

        return False

    def _generalize_rule_group(self, rule_group: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Create a generalized rule from a group of similar rules"""
        if not rule_group:
            return None

        # Use the first rule as a template
        base_rule = rule_group[0].copy()

        # Increase confidence based on group size
        base_rule['confidence'] = min(0.95, base_rule.get('confidence', 0.5) + (len(rule_group) * 0.1))

        # Update metadata
        base_rule['source'] = 'rule_proposal_engine'
        base_rule['group_size'] = len(rule_group)
        base_rule['created_at'] = datetime.now(timezone.utc).isoformat()

        return base_rule


class RuleManager:
    """Manages rule storage, loading, and application"""

    def __init__(self, rules_file: str = "dynamic_rules.json"):
        self.rules_file = rules_file
        self.rules = self._load_rules()

    def _load_rules(self) -> Dict[str, List[Dict[str, Any]]]:
        """Load rules from file"""
        if not os.path.exists(self.rules_file):
            return defaultdict(list)

        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Convert back to defaultdict
                rules = defaultdict(list)
                for lang, rule_list in data.items():
                    rules[lang] = rule_list
                return rules
        except Exception as e:
            print(f"Error loading rules: {e}")
            return defaultdict(list)

    def save_rules(self):
        """Save rules to file"""
        try:
            # Convert defaultdict to regular dict for JSON serialization
            data = dict(self.rules)
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving rules: {e}")

    def add_rule(self, rule: Dict[str, Any]):
        """Add a new rule"""
        language = rule['language']
        self.rules[language].append(rule)
        self.save_rules()

    def get_rules_for_language(self, language: str) -> List[Dict[str, Any]]:
        """Get all rules for a language, sorted by priority"""
        rules = self.rules.get(language, [])

        # Sort by priority: New Rules > Old Rules (by creation date, newest first)
        rules.sort(key=lambda r: r.get('created_at', ''), reverse=True)

        return rules

    def apply_rules_to_code(self, code: str, language: str) -> Tuple[str, List[str]]:
        """Apply rules to code and return fixed code and list of applied fixes"""
        rules = self.get_rules_for_language(language)
        fixed_code = code
        applied_fixes = []

        for rule in rules:
            if rule.get('type') == 'string_replacement':
                # Simple string replacement
                if rule['pattern'] in fixed_code:
                    fixed_code = fixed_code.replace(rule['pattern'], rule['replacement'])
                    applied_fixes.append(f"Applied rule: {rule.get('category', 'unknown')}")

            elif rule.get('type') == 'regex_replacement':
                # Regex replacement
                try:
                    pattern = re.compile(rule['pattern'], re.MULTILINE)
                    if pattern.search(fixed_code):
                        fixed_code = pattern.sub(rule['replacement'], fixed_code)
                        applied_fixes.append(f"Applied regex rule: {rule.get('category', 'unknown')}")
                except re.error:
                    continue  # Skip invalid regex

        return fixed_code, applied_fixes


class HumanVerificationInterface:
    """CLI interface for human verification of proposed rules"""

    def __init__(self, rule_manager: RuleManager, proposal_engine: RuleProposalEngine):
        self.rule_manager = rule_manager
        self.proposal_engine = proposal_engine

    def run_verification_loop(self):
        """Main loop for rule verification"""
        while True:
            print("\n=== Rule Evolution System ===")
            print("1. Check for new rule proposals")
            print("2. View current rules")
            print("3. Test rules on sample code")
            print("4. Exit")

            choice = input("Choose an option: ").strip()

            if choice == '1':
                self._check_proposals()
            elif choice == '2':
                self._view_rules()
            elif choice == '3':
                self._test_rules()
            elif choice == '4':
                break
            else:
                print("Invalid choice. Try again.")

    def _check_proposals(self):
        """Check for and display proposed rules"""
        proposals = self.proposal_engine.analyze_history_for_rules()

        if not proposals:
            print("No new rule proposals found.")
            return

        print(f"\nFound {len(proposals)} rule proposals:")

        for i, proposal in enumerate(proposals, 1):
            print(f"\n--- Proposal {i} ---")
            print(f"Language: {proposal['language']}")
            print(f"Category: {proposal['category']}")
            print(f"Type: {proposal['type']}")
            print(f"Pattern: {proposal['pattern']}")
            print(f"Replacement: {proposal['replacement']}")
            print(f"Confidence: {proposal.get('confidence', 0):.2f}")
            print(f"Source: {proposal['source']}")

            while True:
                response = input("Approve this rule? (y/n/skip): ").strip().lower()
                if response in ['y', 'yes']:
                    self.rule_manager.add_rule(proposal)
                    print("Rule approved and added!")
                    break
                elif response in ['n', 'no']:
                    print("Rule rejected.")
                    break
                elif response == 'skip':
                    print("Rule skipped.")
                    break
                else:
                    print("Please enter y/n/skip")

    def _view_rules(self):
        """Display current rules"""
        for language in ['python', 'cpp', 'javascript']:
            rules = self.rule_manager.get_rules_for_language(language)
            if rules:
                print(f"\n--- {language.upper()} Rules ({len(rules)}) ---")
                for i, rule in enumerate(rules, 1):
                    print(f"{i}. {rule.get('category', 'unknown')}: {rule['pattern']} -> {rule['replacement']}")

    def _test_rules(self):
        """Test rules on sample code"""
        language = input("Enter language (python/cpp/javascript): ").strip().lower()
        print("Enter code to test (end with empty line):")

        code_lines = []
        while True:
            line = input()
            if not line:
                break
            code_lines.append(line)

        code = '\n'.join(code_lines)

        fixed_code, applied_fixes = self.rule_manager.apply_rules_to_code(code, language)

        print("\nOriginal code:")
        print(code)
        print("\nFixed code:")
        print(fixed_code)
        print("\nApplied fixes:")
        for fix in applied_fixes:
            print(f"- {fix}")


# Integration with existing engines
class EnhancedPythonEngine:
    """Enhanced Python engine with dynamic rules"""

    def __init__(self, rule_manager: RuleManager):
        self.rule_manager = rule_manager
        # Keep original engine for fallback
        from python_engine import PythonCodeEngine
        self.original_engine = PythonCodeEngine()

    def fix_code(self, code: str) -> Tuple[str, List[str]]:
        """Apply dynamic rules first, then original engine"""
        # Step 1: Apply dynamic rules (highest priority)
        fixed_code, dynamic_fixes = self.rule_manager.apply_rules_to_code(code, 'python')

        # Step 2: Apply original engine rules
        final_code, engine_fixes = self.original_engine.fix_code(fixed_code)

        # Combine fixes
        all_fixes = dynamic_fixes + engine_fixes

        return final_code, all_fixes


class EnhancedCppEngine:
    """Enhanced C++ engine with dynamic rules"""

    def __init__(self, rule_manager: RuleManager):
        self.rule_manager = rule_manager
        from cpp_engine import CppCodeEngine
        self.original_engine = CppCodeEngine()

    def fix_code(self, code: str) -> Tuple[str, List[str]]:
        """Apply dynamic rules first, then original engine"""
        # Step 1: Apply dynamic rules (highest priority)
        fixed_code, dynamic_fixes = self.rule_manager.apply_rules_to_code(code, 'cpp')

        # Step 2: Apply original engine rules
        final_code, engine_fixes = self.original_engine.fix_code(fixed_code)

        # Combine fixes
        all_fixes = dynamic_fixes + engine_fixes

        return final_code, all_fixes


if __name__ == "__main__":
    # Initialize components
    rule_manager = RuleManager()
    proposal_engine = RuleProposalEngine("code_fixes.db")
    verification_interface = HumanVerificationInterface(rule_manager, proposal_engine)

    # Run the verification interface
    verification_interface.run_verification_loop()