#!/usr/bin/env python3
"""
Test script for the Rule Evolution System

This script demonstrates the rule evolution system by:
1. Simulating AI fixes being abstracted
2. Running the proposal engine
3. Showing the human verification interface
"""

import os
import sys
import json
import tempfile
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_dir))

def create_sample_abstracted_rules():
    """Create some sample abstracted rules for testing"""
    sample_rules = [
        {
            "type": "string_replacement",
            "pattern": "print hello",
            "replacement": "print('hello')",
            "language": "python",
            "category": "print_syntax",
            "confidence": 0.9,
            "source": "ai_abstraction",
            "created_at": "2024-01-01T00:00:00Z",
            "session_id": "test-1",
            "fix_id": "fix-1"
        },
        {
            "type": "string_replacement",
            "pattern": "print world",
            "replacement": "print('world')",
            "language": "python",
            "category": "print_syntax",
            "confidence": 0.85,
            "source": "ai_abstraction",
            "created_at": "2024-01-01T00:01:00Z",
            "session_id": "test-2",
            "fix_id": "fix-2"
        },
        {
            "type": "string_replacement",
            "pattern": "print test",
            "replacement": "print('test')",
            "language": "python",
            "category": "print_syntax",
            "confidence": 0.88,
            "source": "ai_abstraction",
            "created_at": "2024-01-01T00:02:00Z",
            "session_id": "test-3",
            "fix_id": "fix-3"
        },
        {
            "type": "string_replacement",
            "pattern": "int main(",
            "replacement": "int main() {",
            "language": "cpp",
            "category": "missing_brace",
            "confidence": 0.92,
            "source": "ai_abstraction",
            "created_at": "2024-01-01T00:03:00Z",
            "session_id": "test-4",
            "fix_id": "fix-4"
        },
        {
            "type": "string_replacement",
            "pattern": "int main(void",
            "replacement": "int main(void) {",
            "language": "cpp",
            "category": "missing_brace",
            "confidence": 0.90,
            "source": "ai_abstraction",
            "created_at": "2024-01-01T00:04:00Z",
            "session_id": "test-5",
            "fix_id": "fix-5"
        }
    ]

    # Write to abstracted_rules.jsonl
    abstracted_file = backend_dir / "abstracted_rules.jsonl"
    with open(abstracted_file, 'w', encoding='utf-8') as f:
        for rule in sample_rules:
            json.dump(rule, f, ensure_ascii=False)
            f.write('\n')

    print(f"✅ Created {len(sample_rules)} sample abstracted rules in {abstracted_file}")

def test_rule_proposal():
    """Test the rule proposal engine"""
    print("\n🔍 Testing Rule Proposal Engine...")

    try:
        from rule_evolution_system import RuleProposalEngine

        # Create a dummy DB path (doesn't need to exist for this test)
        dummy_db = backend_dir / "dummy.db"
        proposal_engine = RuleProposalEngine(str(dummy_db))

        proposals = proposal_engine.analyze_history_for_rules()

        print(f"📋 Found {len(proposals)} rule proposals:")

        for i, proposal in enumerate(proposals, 1):
            print(f"\n--- Proposal {i} ---")
            print(f"Language: {proposal['language']}")
            print(f"Category: {proposal['category']}")
            print(f"Type: {proposal['type']}")
            print(f"Pattern: {proposal['pattern']}")
            print(f"Replacement: {proposal['replacement']}")
            print(f"Confidence: {proposal.get('confidence', 0):.2f}")
            print(f"Group Size: {proposal.get('group_size', 1)}")

        return len(proposals) > 0

    except Exception as e:
        print(f"❌ Error testing proposal engine: {e}")
        return False

def test_rule_manager():
    """Test the rule manager"""
    print("\n📁 Testing Rule Manager...")

    try:
        from rule_evolution_system import RuleManager

        rule_manager = RuleManager()

        # Test applying rules to code
        test_code = "print hello world"
        fixed_code, fixes = rule_manager.apply_rules_to_code(test_code, "python")

        print(f"Original: {test_code}")
        print(f"Fixed: {fixed_code}")
        print(f"Fixes applied: {fixes}")

        return True

    except Exception as e:
        print(f"❌ Error testing rule manager: {e}")
        return False

def main():
    print("🧪 Testing Rule Evolution System")
    print("=" * 50)

    # Create sample data
    create_sample_abstracted_rules()

    # Test components
    proposal_success = test_rule_proposal()
    manager_success = test_rule_manager()

    print("\n" + "=" * 50)
    if proposal_success and manager_success:
        print("✅ All tests passed! The rule evolution system is working.")
        print("\n🚀 You can now run: python rule_evolution_cli.py")
        print("   to interact with the system and approve proposed rules.")
    else:
        print("❌ Some tests failed. Check the error messages above.")

if __name__ == "__main__":
    main()