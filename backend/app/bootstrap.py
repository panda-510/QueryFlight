from app.config import Settings
from app.database import demo_engine, metadata_engine
from app.demo.seed import initialize_demo
from app.metadata import initialize_metadata


def main() -> None:
    settings = Settings()
    demo = demo_engine(settings)
    metadata = metadata_engine(settings)
    try:
        initialize_demo(demo)
        initialize_metadata(metadata)
    finally:
        demo.dispose()
        metadata.dispose()
    print("Synthetic shop and local workspace initialized.")


if __name__ == "__main__":
    main()
