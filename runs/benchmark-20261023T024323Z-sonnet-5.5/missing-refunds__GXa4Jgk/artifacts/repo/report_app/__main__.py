import argparse
from pathlib import Path

from report_app.client import fetch_orders, fetch_refunds
from report_app.report import order_rows, render_report


def main():
    parser = argparse.ArgumentParser(description="Отчёт о продажах")
    parser.add_argument("--month", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = order_rows(fetch_orders(args.month), fetch_refunds())
    args.output.write_text(render_report(args.month, rows), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
