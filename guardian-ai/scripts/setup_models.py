import shutil
import subprocess
import sys
from core.hardware import detect_hardware


def main() -> None:
    hw = detect_hardware()
    print(f"Tier: {hw.recommended_tier.upper()} | RAM: {hw.total_ram_gb} GB | Free Disk: {hw.free_disk_gb} GB")
    if hw.free_disk_gb < 15:
        print("Warning: Less than 15 GB free disk space.")
        sys.exit(1)
    if shutil.which("ollama") is None:
        print("Install Ollama first: brew install ollama")
        sys.exit(1)
    if input(f"Pull {hw.recommended_text_model} and {hw.recommended_vision_model}? [y/N]: ").strip().lower() == "y":
        for model in {hw.recommended_text_model, hw.recommended_vision_model}:
            subprocess.run(["ollama", "pull", model], check=True)


if __name__ == "__main__":
    main()
