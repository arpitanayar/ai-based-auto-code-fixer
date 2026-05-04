#!/usr/bin/env python3
"""
Rule Evolution System CLI

This script provides a command-line interface for managing the Automated Rule Evolution system.
It allows you to:
- Check for new rule proposals based on AI fix history
- View and approve proposed rules
- Test rules on sample code
- View current active rules
"""

import os
import sys
import json
from pathlib import Path

# Add the backend directory to the path so we can import our modules
backend_dir = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_dir))

try:
    from rule_evolution_system import (
        RuleManager,
        RuleProposalEngine,
        HumanVerificationInterface
    )
except ImportError as e:
    print(f"Error importing rule evolution system: {e}")
    print("Make sure you're running this from the project root directory.")
    sys.exit(1)


def main():
    print("🤖 Automated Rule Evolution System")
    print("=" * 50)

    # Initialize components
    db_path = backend_dir / "code_fixes.db"
    rule_manager = RuleManager()
    proposal_engine = RuleProposalEngine(str(db_path))
    verification_interface = HumanVerificationInterface(rule_manager, proposal_engine)

    # Check if we have any abstracted rules
    abstracted_rules_file = backend_dir / "abstracted_rules.jsonl"
    if abstracted_rules_file.exists():
        with open(abstracted_rules_file, 'r') as f:
            rule_count = sum(1 for line in f if line.strip())
        print(f"📊 Found {rule_count} abstracted AI fixes available for analysis")
    else:
        print("📊 No abstracted AI fixes found yet. Use the code fixer with AI enabled to generate data.")

    # Run the verification interface
    try:
        verification_interface.run_verification_loop()
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()