"""One-click continuous screen-control training cycle for Fairy AI.

Reads the active provider/model from Fairy's Storage, runs the 3-tier UIA-verified
benchmark curriculum (`--train`), prints updated playbook statistics, and exports a
sanitized ChatML SFT dataset to `%LOCALAPPDATA%/Fairy AI/exports/desktop_sft.jsonl`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fairy import control_bench, desktop_trainer, paths  # noqa: E402
from fairy.core import CLOUD_PROVIDERS, Profile, Provider  # noqa: E402
from fairy.storage import Storage  # noqa: E402


def active_profile(data_folder: Path | None = None) -> Profile:
    folder = data_folder or paths.data_dir()
    store = Storage(folder / "fairy.sqlite3")
    try:
        raw = store.preference("provider", Provider.LM_STUDIO.value)
        try:
            kind = Provider(raw)
        except ValueError:
            kind = Provider.LM_STUDIO
        return store.profile(kind)
    finally:
        store.close()


def default_export_path(data_folder: Path | None = None) -> Path:
    folder = data_folder or paths.data_dir()
    return folder / "exports" / "desktop_sft.jsonl"


def build_bench_argv(
    profile: Profile,
    *,
    level: str = "all",
    repeat: int = 1,
    cloud: bool = False,
    skip_trained: bool = False,
    cooldown: float = 0.0,
    until_saturated: bool = False,
    max_rounds: int = 5,
) -> list[str]:
    argv = [
        "--provider",
        profile.provider.value,
        "--model",
        profile.model,
        "--level",
        level,
        "--repeat",
        str(max(1, int(repeat))),
        "--train",
    ]
    if skip_trained:
        argv.append("--skip-trained")
    if cooldown > 0:
        argv.extend(["--cooldown", str(cooldown)])
    if until_saturated:
        argv.extend(["--until-saturated", "--max-rounds", str(max(1, int(max_rounds)))])
    if profile.endpoint:
        argv.extend(["--endpoint", profile.endpoint])
    if cloud or profile.provider not in CLOUD_PROVIDERS:
        if profile.provider in CLOUD_PROVIDERS:
            argv.append("--cloud")
    return argv


def main(argv: list[str] | None = None, *, input_fn=input) -> int:
    parser = argparse.ArgumentParser(
        prog="python tools/train_cycle.py",
        description="Run Fairy AI continuous screen-control training & export ChatML SFT dataset.",
    )
    parser.add_argument("--data", default="", help="Fairy data folder (default: app data_dir)")
    parser.add_argument(
        "--level",
        choices=("basic", "intermediate", "complex", "platforms", "all"),
        default="all",
        help="Training curriculum level (default: all)",
    )
    parser.add_argument("--repeat", type=int, default=1, help="Rounds per task (default: 1)")
    parser.add_argument("--provider", default="", help="Override saved provider")
    parser.add_argument("--model", default="", help="Override saved model")
    parser.add_argument("--cloud", action="store_true", help="Confirm sending screen text to cloud")
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="Skip running tasks; only print stats and export desktop_sft.jsonl",
    )
    parser.add_argument(
        "--skip-trained",
        action="store_true",
        help="Skip tasks that already have a verified playbook",
    )
    parser.add_argument(
        "--cooldown",
        type=float,
        default=0.0,
        help="Seconds to pause between tasks",
    )
    parser.add_argument(
        "--until-saturated",
        "--saturate",
        action="store_true",
        help="Loop remaining tasks until all pass or no new progress is made",
    )
    parser.add_argument(
        "--max-rounds",
        type=int,
        default=5,
        help="Maximum rounds for --until-saturated (default: 5)",
    )
    parser.add_argument(
        "--include-live",
        action="store_true",
        help="Also include unverified live chat playbooks in the exported .jsonl",
    )
    args = parser.parse_args(argv)

    data_folder = Path(args.data) if args.data else paths.data_dir()
    profile = active_profile(data_folder)
    if args.provider:
        kind = next((p for p in Provider if p.value.lower() == args.provider.lower()), None)
        if kind is None:
            print("ไม่รู้จัก provider:", args.provider)
            return 2
        profile = Profile(kind, profile.endpoint if kind == profile.provider else "", args.model or profile.model)
    elif args.model:
        profile = Profile(profile.provider, profile.endpoint, args.model)

    bench_code = 0
    if not args.export_only:
        if not profile.model:
            print("ยังไม่ได้เลือกโมเดลใน Fairy Settings (หรือส่ง --model <ชื่อโมเดล>)")
            return 2
        cloud_ok = args.cloud
        if profile.provider in CLOUD_PROVIDERS and not cloud_ok:
            ans = input_fn(
                f"โมเดลปัจจุบันคือ {profile.provider.value} ({profile.model}) ซึ่งส่งข้อมูลหน้าต่างขึ้น Cloud — อนุญาตให้เริ่มเทรนไหม? [y/N]: "
            ).strip().lower()
            if ans not in {"y", "yes", "ใช่"}:
                print("ยกเลิกการเทรนบน Cloud (ยังไม่ได้ส่งข้อมูลออกนอกเครื่อง)")
                return 2
            cloud_ok = True
        print(f"เริ่มฝึกคุมจอระดับ '{args.level}' ด้วย {profile.provider.value}: {profile.model}")
        bench_code = control_bench.main(
            build_bench_argv(
                profile,
                level=args.level,
                repeat=args.repeat,
                cloud=cloud_ok,
                skip_trained=args.skip_trained,
                cooldown=args.cooldown,
                until_saturated=args.until_saturated,
                max_rounds=args.max_rounds,
            )
        )

    export_path = default_export_path(data_folder)
    trainer_argv = ["--data", str(data_folder), "--stats", "--export", str(export_path)]
    if args.include_live:
        trainer_argv.append("--include-live")
    desktop_trainer.main(trainer_argv)
    if bench_code == 0 or args.export_only:
        print(f"\nพร้อมใช้งาน! ไฟล์สำหรับนำไป Fine-tune (Colab): {export_path}")
    else:
        print(f"\n⚠️ การเทรนยังไม่ครบทุกข้อ (ดูสาเหตุ/ข้อความแจ้งเตือนด้านบน) — ส่งออกเท่าที่ผ่านแล้วที่: {export_path}")
    return bench_code


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
