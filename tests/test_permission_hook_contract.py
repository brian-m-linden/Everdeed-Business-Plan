import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOOKS = {
    "business_plans/funding.py": {"has_permission"},
    "business_plans/validation.py": {"has_permission"},
    "business_plans/development.py": {"has_permission"},
    "business_plans/founder_context.py": {"has_permission"},
    "business_plans/engagement.py": {"has_permission"},
    "business_plans/coordination.py": {"has_permission"},
    "business_plans/planning.py": {"setup_has_permission"},
}


class PermissionHookContract(unittest.TestCase):
    def test_hooks_use_frappe_ptype_argument(self):
        for filename, names in HOOKS.items():
            tree = ast.parse((ROOT / filename).read_text())
            functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
            for name in names:
                with self.subTest(filename=filename, function=name):
                    function = functions[name]
                    args = [argument.arg for argument in function.args.args]
                    self.assertIn("ptype", args)
                    self.assertNotIn("permission_type", args)
                    self.assertNotIn(
                        "permission_type",
                        {node.id for node in ast.walk(function) if isinstance(node, ast.Name)},
                    )


if __name__ == "__main__":
    unittest.main()
