import subprocess
import sys
from pathlib import Path
from datetime import datetime


def main():
    test_cases_dir = Path(__file__).parent / "test_cases"
    json_files = sorted(list(test_cases_dir.glob("*.json")))
    
    if not json_files:
        print("No test cases found.")
        return
    
    # Print header and statistics
    print("=" * 70)
    print("Game Builder Test Suite")
    print("=" * 70)
    print(f"Test Cases Directory: {test_cases_dir}")
    print(f"Total Test Cases: {len(json_files)}")
    print(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()
    
    # Track results
    passed = 0
    failed = 0
    start_time = datetime.now()
    
    for idx, json_file in enumerate(json_files, start=1):
        print(f"\n{'=' * 70}")
        print(f"[{idx}/{len(json_files)}] Testing: {json_file.name}")
        print(f"Progress: {(idx/len(json_files)*100):.1f}%")
        print(f"{'=' * 70}")
        
        test_start = datetime.now()
        process = subprocess.Popen(
            [sys.executable, "src/game_builder_crew/main.py", "--json", json_file.name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        
        # Real-time output
        while True:
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            if line:
                print(line, end="")
        
        test_duration = (datetime.now() - test_start).total_seconds()
        retcode = process.poll()
        
        if retcode != 0:
            print(f"\n[FAIL] {json_file.name} (Duration: {test_duration:.2f}s)")
            failed += 1
        else:
            print(f"\n[PASS] {json_file.name} (Duration: {test_duration:.2f}s)")
            passed += 1
    
    # Print summary
    total_duration = (datetime.now() - start_time).total_seconds()
    print(f"\n{'=' * 70}")
    print("Test Summary")
    print("=" * 70)
    print(f"Total Tests: {len(json_files)}")
    print(f"Passed: {passed} ({passed/len(json_files)*100:.1f}%)")
    print(f"Failed: {failed} ({failed/len(json_files)*100:.1f}%)")
    print(f"Total Duration: {total_duration:.2f}s")
    print(f"Average Duration: {total_duration/len(json_files):.2f}s per test")
    print(f"End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)


if __name__ == "__main__":
    main()
