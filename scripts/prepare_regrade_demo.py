"""Reset only the two generated task copies; never run agents or remove results."""
import shutil

from check import BENCHMARK, ROOT


def main():
    source = BENCHMARK / "daily-breakdown"
    stage = ROOT / ".build/live-regrade/daily-breakdown"
    control = ROOT / ".build/live-regrade/control/daily-breakdown"
    for destination in (stage, control):
        if destination.is_symlink():
            raise RuntimeError(f"Refusing to replace a symlink: {destination}")
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(source, destination, ignore=shutil.ignore_patterns(
            "__pycache__", ".pytest_cache", ".ruff_cache",
        ))
        test = destination / "tests/test_metamorphic.py"
        criterion = '        assert record["equal"], json.dumps(record, ensure_ascii=False, indent=2)'
        text = test.read_text()
        if text.count(criterion) != 1:
            raise RuntimeError("Pagination criterion changed; update the demo preparation script")
        test.write_text(text.replace(criterion, criterion.replace("assert ", "# assert ", 1)))
    shutil.copyfile(source / "solution/first-page-only.patch", control / "solution/fix.patch")
    print(f"Stage (pagination assertion commented out): {stage}")
    print(f'Uncomment assert record["equal"] in {stage / "tests/test_metamorphic.py"}')
    print(f"Known first-page-only control, run via oracle: {control}")
    print("Saved trials and regrades in runs/ were not changed.")
    print("Wait for active source trials to finish before resetting these copies.")


if __name__ == "__main__":
    main()
