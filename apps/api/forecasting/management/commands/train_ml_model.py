import json

from django.core.management.base import BaseCommand

from forecasting.ml.lifecycle import decide, train_candidate


class Command(BaseCommand):
    help = "Train a candidate model; promote it only if it beats the release gates and the champion."

    def add_arguments(self, parser):
        parser.add_argument("--no-decide", action="store_true", help="Register as candidate only")

    def handle(self, *args, no_decide, **opts):
        mv = train_candidate()
        self.stdout.write(self.style.SUCCESS(f"Candidate {mv.version}"))
        if not no_decide:
            self.stdout.write(json.dumps(decide(mv), indent=1, default=str))
