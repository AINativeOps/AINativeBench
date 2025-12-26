import subprocess
from pathlib import Path


def run_tests():
    test_cases_dir = Path("test_cases")
    # Get all markdown files but exclude README files to minimize processing cost
    md_files = sorted([f for f in test_cases_dir.glob("*.md") if not f.name.lower().startswith("readme")])

    if not md_files:
        print("No markdown files found in test_cases directory")
        return

    print(f"Found {len(md_files)} test files\n")

    for i, md_file in enumerate(md_files, 1):
        print(f"{'='*60}")
        print(f"Test {i}/{len(md_files)}: {md_file}")
        print(f"{'='*60}")

        cmd = ["uv", "run", "src/markdown_validator/main.py", str(md_file)]

        try:
            result = subprocess.run(cmd)
            print(f"\n✓ Test completed (Exit code: {result.returncode})")
        except Exception as e:
            print(f"\n✗ Error: {e}")


if __name__ == "__main__":
    run_tests()
