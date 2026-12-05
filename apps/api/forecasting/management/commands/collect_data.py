from django.core.management.base import BaseCommand

from forecasting.ml.data.collect import collect_all, coverage


class Command(BaseCommand):
    help = "Collect market, derivatives, sentiment, macro and on-chain data into the point-in-time store."

    def add_arguments(self, parser):
        parser.add_argument("--intervals", default="1d,4h,1h,15m")
        parser.add_argument("--groups", default="spot,derivatives,sentiment,macro,onchain,global,news")

    def handle(self, *args, intervals, groups, **opts):
        rep = collect_all(intervals=tuple(intervals.split(",")), groups=tuple(groups.split(",")))
        self.stdout.write(self.style.SUCCESS(f"{len(rep.ok)} series updated"))
        for f in rep.failed:
            self.stderr.write(self.style.ERROR(f"FAILED {f}"))
        for c in coverage():
            self.stdout.write(f"{c['series']:26} {c['state']:8} {c['rows']:>7} rows  {str(c['first'])[:10]} -> "
                              f"{str(c['last'])[:16]}  age={c['age_hours']}h  {c['source']}")
