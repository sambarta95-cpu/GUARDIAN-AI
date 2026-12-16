from dataclasses import dataclass
import platform
import shutil
import psutil


@dataclass(frozen=True)
class HardwareProfile:
    os_name: str
    architecture: str
    is_apple_silicon: bool
    total_ram_gb: float
    available_ram_gb: float
    free_disk_gb: float
    recommended_tier: str
    recommended_text_model: str
    recommended_vision_model: str
    recommended_stt_backend: str


def detect_hardware() -> HardwareProfile:
    os_name = platform.system()
    arch = platform.machine().lower()
    is_apple_silicon = os_name == "Darwin" and arch in ("arm64", "aarch64")

    mem = psutil.virtual_memory()
    total_ram_gb = round(mem.total / (1024**3), 1)
    available_ram_gb = round(mem.available / (1024**3), 1)

    disk = shutil.disk_usage(".")
    free_disk_gb = round(disk.free / (1024**3), 1)

    if total_ram_gb >= 32:
        tier = "pro"
        text_model = "qwen3:14b"
        vision_model = "qwen2.5vl:7b"
    elif total_ram_gb >= 16:
        tier = "balanced"
        text_model = "qwen3:8b"
        vision_model = "gemma3:4b"
    else:
        tier = "light"
        text_model = "qwen3:4b"
        vision_model = "gemma3:4b"

    stt_backend = "mlx-whisper" if is_apple_silicon else "faster-whisper"

    return HardwareProfile(
        os_name=os_name,
        architecture=arch,
        is_apple_silicon=is_apple_silicon,
        total_ram_gb=total_ram_gb,
        available_ram_gb=available_ram_gb,
        free_disk_gb=free_disk_gb,
        recommended_tier=tier,
        recommended_text_model=text_model,
        recommended_vision_model=vision_model,
        recommended_stt_backend=stt_backend,
    )
