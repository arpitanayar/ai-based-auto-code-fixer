# Automated Rule Evolution System

This system implements an intelligent rule evolution mechanism for the Hybrid Code Fixer that can learn from AI fixes and automatically create new rules, gradually reducing dependence on AI.

## Architecture

### Core Components

1. **RuleAbstractionEngine**
   - Analyzes differences between original code and AI fixes
   - Creates abstract rules (string replacements, regex patterns)
   - Categorizes fixes by type (missing semicolons, print syntax, etc.)

2. **RuleProposalEngine**
   - Monitors AI fix history stored in `abstracted_rules.jsonl`
   - Identifies patterns that occur 3+ times
   - Proposes generalized rules for human approval

3. **RuleManager**
   - Stores approved rules in `dynamic_rules.json`
   - Applies rules with priority: New Rules > Old Rules > Memory > AI
   - Provides rule loading, saving, and application logic

4. **HumanVerificationInterface**
   - CLI interface for reviewing proposed rules
   - Allows approval/rejection of rule suggestions
   - Provides testing capabilities for rules

5. **Enhanced Engines**
   - `EnhancedPythonEngine` and `EnhancedCppEngine`
   - Apply dynamic rules before falling back to hardcoded rules
   - Maintain backward compatibility

### Data Flow

```
User Code → Rule-based Engine → AI Fallback → Rule Abstraction → Storage
                                      ↓
Rule Proposal Engine → Human Verification → Rule Manager → Enhanced Engine
```

### Priority System

1. **New Rules** (dynamic_rules.json) - Highest priority
2. **Old Rules** (hardcoded in engines) - Medium priority
3. **Memory** (future enhancement) - Lower priority
4. **AI** (OpenAI GPT) - Lowest priority, fallback only

## Usage

### 1. Setup

The system is automatically integrated with the main Flask app. When AI fixes are applied, they are automatically abstracted and stored.

### 2. Running the Rule Evolution CLI

```bash
cd /path/to/ai-code-fixer
python rule_evolution_cli.py
```

### 3. CLI Options

- **Check for new rule proposals**: Analyzes stored AI fixes and suggests new rules
- **View current rules**: Shows all active dynamic rules by language
- **Test rules**: Apply rules to sample code to see how they work
- **Approve/Reject**: Human-in-the-loop verification of proposed rules

### 4. Integration with Main App

The system automatically:
- Captures AI fixes during normal operation
- Abstracts them into potential rules
- Stores them for later analysis
- Applies approved rules with highest priority

## File Structure

```
backend/
├── rule_evolution_system.py    # Core rule evolution logic
├── app.py                      # Modified to integrate rule evolution
├── abstracted_rules.jsonl      # Storage for abstracted AI fixes
└── dynamic_rules.json          # Storage for approved rules

rule_evolution_cli.py           # CLI interface for rule management
```

## Rule Format

```json
{
  "type": "string_replacement|regex_replacement",
  "pattern": "original code pattern",
  "replacement": "fixed code pattern",
  "language": "python|cpp|javascript",
  "category": "missing_semicolon|print_syntax|etc",
  "confidence": 0.85,
  "source": "ai_abstraction|rule_proposal_engine",
  "created_at": "2024-01-01T00:00:00Z"
}
```

## Example Workflow

1. **AI Fix Capture**: User submits buggy code, rule engine fails, AI fixes it
2. **Abstraction**: System analyzes the diff and creates rule: `"print hello" → "print('hello')"`
3. **Pattern Recognition**: After 3+ similar fixes, system proposes a general rule
4. **Human Verification**: Developer reviews and approves the rule via CLI
5. **Rule Integration**: Approved rule is added to `dynamic_rules.json`
6. **Priority Application**: Future similar cases use the rule before trying AI

## Benefits

- **Gradual AI Replacement**: Each approved rule reduces AI dependency
- **Human Oversight**: All rules require human approval
- **Pattern Learning**: System learns from AI successes
- **Performance**: Rules are much faster than AI calls
- **Cost Reduction**: Fewer AI API calls over time

## Future Enhancements

- **Memory System**: Learn from user feedback and corrections
- **Rule Conflict Resolution**: Handle conflicting rules
- **Rule Metrics**: Track rule effectiveness and usage
- **Advanced Abstraction**: AST-based rule generation
- **Rule Versioning**: Track rule evolution over time</content>
<parameter name="filePath">c:\Users\HP\ai-code-fixer\RULE_EVOLUTION_README.md