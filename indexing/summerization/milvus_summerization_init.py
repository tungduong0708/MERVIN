#!/usr/bin/env python3
"""
Milvus Summarization Database Initialization for AIC Challenge 2025

This script initializes a Milvus vector database for summarization search functionality.
It loads summarization embeddings from summerization_embeddings.json and creates a searchable collection.

Features:
- Summarization text embeddings with metadata
- Video segment information
- Optimized for semantic text search
- Cosine similarity search
- Batch processing for memory efficiency

Usage:
    python milvus_summerization_init.py

Author: AIC Challenge 2025 Team
Date: November 2025
"""

import json
import logging
import sys
import time
from pathlib import Path
from typing import List, Dict, Optional
from tqdm import tqdm
import numpy as np

# Milvus imports
try:
    from pymilvus import (
        connections,
        db,
        Collection,
        CollectionSchema,
        FieldSchema,
        DataType,
        utility,
    )
except ImportError:
    print("❌ Error: pymilvus not installed. Please run: pip install pymilvus")
    sys.exit(1)


# Configuration
class MilvusSummerizationConfig:
    """Milvus summarization database configuration"""

    MILVUS_HOST = "localhost"
    MILVUS_PORT = "19530"
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "summerization_embeddings"
    FEATURE_DIM = 768  # Vietnamese embedding model dimension
    INDEX_TYPE = "IVF_FLAT"
    METRIC_TYPE = "COSINE"
    NLIST = 1024  # Number of cluster units for index
    BATCH_SIZE = 1000  # Records per batch for insertion


class SummerizationDataPaths:
    """Summarization data paths configuration"""

    BASE_DIR = Path(__file__).parent.parent.parent
    SUMMERIZATION_DIR = BASE_DIR / "services" / "search-api" / "summerization"
    EMBEDDINGS_FILE = SUMMERIZATION_DIR / "summerization_embeddings.json"
    CONFIG_OUTPUT_PATH = SUMMERIZATION_DIR / "milvus_config.json"


# Setup logging
def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler("milvus_summerization_init.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    # Set encoding for StreamHandler on Windows
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.StreamHandler):
            handler.stream.reconfigure(encoding='utf-8')
    return logging.getLogger(__name__)


logger = setup_logging()


class SummerizationDataLoader:
    """Handles loading and processing of summarization embeddings"""

    @staticmethod
    def load_embeddings(embeddings_path: Path) -> Optional[List[Dict]]:
        """Load embeddings from JSON file"""
        try:
            logger.info(f"Loading embeddings from: {embeddings_path}")
            
            # Check file size
            file_size_mb = embeddings_path.stat().st_size / (1024 * 1024)
            logger.info(f"File size: {file_size_mb:.2f} MB")
            
            with open(embeddings_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            logger.info(f"Successfully loaded {len(data)} embeddings")
            return data

        except FileNotFoundError:
            logger.error(f"Embeddings file not found: {embeddings_path}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON file: {e}")
            logger.error(f"Check if the file is valid JSON")
            return None
        except MemoryError:
            logger.error(f"Out of memory loading file (size: {file_size_mb:.2f} MB)")
            logger.error("Try increasing available RAM or use streaming JSON parser")
            return None
        except Exception as e:
            logger.error(f"Unexpected error loading embeddings: {e}")
            logger.error(f"Error type: {type(e).__name__}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return None

    @staticmethod
    def validate_embedding_data(data: List[Dict]) -> bool:
        """Validate the structure of embedding data"""
        required_fields = ["video_id", "sentence_id", "text", "embedding"]

        if not data:
            logger.error("No data found in embeddings file")
            return False

        sample_size = min(5, len(data))
        for i, entry in enumerate(data[:sample_size]):
            missing_fields = [field for field in required_fields if field not in entry]
            if missing_fields:
                logger.error(f"Entry {i} missing fields: {missing_fields}")
                logger.error(f"Available fields: {list(entry.keys())}")
                return False

            # Validate embedding dimension
            if not isinstance(entry["embedding"], list):
                logger.error(f"Entry {i}: embedding is not a list")
                return False

            embedding_dim = len(entry["embedding"])
            if embedding_dim != MilvusSummerizationConfig.FEATURE_DIM:
                logger.warning(
                    f"Entry {i}: embedding dimension {embedding_dim} != expected {MilvusSummerizationConfig.FEATURE_DIM}"
                )
                MilvusSummerizationConfig.FEATURE_DIM = embedding_dim

        logger.info(f"Data validation passed for {len(data)} entries")
        logger.info(f"Embedding dimension: {MilvusSummerizationConfig.FEATURE_DIM}")
        return True


class MilvusSummerizationManager:
    """Manages Milvus database operations for summarization data"""

    def __init__(self, config: MilvusSummerizationConfig):
        self.config = config
        self.collection = None

    def setup_connection(self) -> bool:
        """Setup connection to Milvus server"""
        try:
            connections.connect(
                "default", host=self.config.MILVUS_HOST, port=self.config.MILVUS_PORT
            )
            logger.info(
                f"Connected to Milvus at {self.config.MILVUS_HOST}:{self.config.MILVUS_PORT}"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            logger.error("Make sure Milvus server is running on localhost:19530")
            return False

    def create_database(self) -> bool:
        """Create database if it doesn't exist"""
        try:
            existing_dbs = db.list_database()
            logger.info(f"Existing databases: {existing_dbs}")

            if self.config.DATABASE_NAME not in existing_dbs:
                db.create_database(self.config.DATABASE_NAME)
                logger.info(f"Created database: {self.config.DATABASE_NAME}")
            else:
                logger.info(f"Database {self.config.DATABASE_NAME} already exists")

            # Use the database
            db.using_database(self.config.DATABASE_NAME)
            logger.info(f"Using database: {self.config.DATABASE_NAME}")
            return True

        except Exception as e:
            logger.error(f"Error creating/using database: {e}")
            return False

    def create_collection_schema(self) -> CollectionSchema:
        """Create collection schema for summarization embeddings"""
        fields = [
            FieldSchema(
                name="id", dtype=DataType.INT64, is_primary=True, auto_id=True
            ),
            FieldSchema(name="video_id", dtype=DataType.VARCHAR, max_length=50),
            FieldSchema(name="sentence_id", dtype=DataType.INT64),
            FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=5000),
            FieldSchema(
                name="embedding",
                dtype=DataType.FLOAT_VECTOR,
                dim=self.config.FEATURE_DIM,
            ),
        ]

        schema = CollectionSchema(
            fields=fields,
            description="Summarization embeddings for video search",
        )

        return schema

    def create_collection(self) -> bool:
        """Create collection if it doesn't exist"""
        try:
            # Check if collection exists
            if utility.has_collection(self.config.COLLECTION_NAME):
                logger.warning(
                    f"Collection {self.config.COLLECTION_NAME} already exists"
                )
                response = input("Do you want to drop and recreate it? (yes/no): ")
                if response.lower() == "yes":
                    utility.drop_collection(self.config.COLLECTION_NAME)
                    logger.info(f"Dropped existing collection: {self.config.COLLECTION_NAME}")
                else:
                    logger.info("Using existing collection")
                    self.collection = Collection(self.config.COLLECTION_NAME)
                    return True

            # Create new collection
            schema = self.create_collection_schema()
            self.collection = Collection(
                name=self.config.COLLECTION_NAME, schema=schema
            )
            logger.info(f"Created collection: {self.config.COLLECTION_NAME}")
            return True

        except Exception as e:
            logger.error(f"Error creating collection: {e}")
            return False

    def create_index(self) -> bool:
        """Create index on the collection"""
        try:
            index_params = {
                "index_type": self.config.INDEX_TYPE,
                "metric_type": self.config.METRIC_TYPE,
                "params": {"nlist": self.config.NLIST},
            }

            logger.info("Creating index on embedding field...")
            self.collection.create_index(field_name="embedding", index_params=index_params)
            logger.info(f"Index created: {self.config.INDEX_TYPE}")
            return True

        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False

    def load_collection(self) -> bool:
        """Load collection into memory"""
        try:
            logger.info("Loading collection into memory...")
            self.collection.load()
            logger.info("Collection loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Error loading collection: {e}")
            return False


class SummerizationDataProcessor:
    """Processes and inserts summarization data into Milvus"""

    def __init__(self, collection: Collection, config: MilvusSummerizationConfig):
        self.collection = collection
        self.config = config

    def prepare_data_batch(
        self, data: List[Dict], start_idx: int, batch_size: int
    ) -> Optional[List]:
        """Prepare a batch of data for insertion"""
        end_idx = min(start_idx + batch_size, len(data))
        batch_data = data[start_idx:end_idx]

        if not batch_data:
            return None

        try:
            video_ids = [entry["video_id"] for entry in batch_data]
            sentence_ids = [int(entry["sentence_id"]) for entry in batch_data]

            # Process text (lowercase and handle encoding)
            texts = []
            for entry in batch_data:
                text = entry["text"].lower()
                # Ensure text fits in VARCHAR(5000)
                if len(text.encode("utf-8")) > 4999:
                    text_bytes = text.encode("utf-8")[:4999]
                    # Ensure we don't cut in the middle of a multi-byte character
                    while len(text_bytes) > 0:
                        try:
                            text = text_bytes.decode("utf-8")
                            break
                        except UnicodeDecodeError:
                            text_bytes = text_bytes[:-1]
                texts.append(text)

            # Process embeddings
            embeddings = [entry["embedding"] for entry in batch_data]
            embeddings = [[float(x) for x in emb] for emb in embeddings]

            return [video_ids, sentence_ids, texts, embeddings]

        except Exception as e:
            logger.error(f"Error preparing batch data: {e}")
            logger.error(f"Sample entry: {batch_data[0] if batch_data else 'None'}")
            return None

    def insert_data(self, data: List[Dict]) -> bool:
        """Insert data into collection in batches"""
        try:
            total_entries = len(data)
            logger.info(f"Starting insertion of {total_entries} entries...")

            inserted_count = 0
            start_time = time.time()

            # Process in batches
            with tqdm(total=total_entries, desc="Inserting data") as pbar:
                for i in range(0, total_entries, self.config.BATCH_SIZE):
                    batch = self.prepare_data_batch(data, i, self.config.BATCH_SIZE)

                    if batch is None:
                        logger.warning(f"Skipping batch starting at index {i}")
                        continue

                    # Insert batch
                    self.collection.insert(batch)
                    batch_size = len(batch[0])
                    inserted_count += batch_size
                    pbar.update(batch_size)

                    # Flush periodically
                    if (i // self.config.BATCH_SIZE + 1) % 10 == 0:
                        self.collection.flush()

            # Final flush
            self.collection.flush()

            insertion_time = time.time() - start_time
            logger.info(
                f"Successfully inserted {inserted_count}/{total_entries} entries in {insertion_time:.2f}s"
            )

            return True

        except Exception as e:
            logger.error(f"Error during data insertion: {e}")
            return False


def validate_paths() -> bool:
    """Validate that all required paths exist"""
    paths = SummerizationDataPaths()

    if not paths.EMBEDDINGS_FILE.exists():
        logger.error(f"Embeddings file not found: {paths.EMBEDDINGS_FILE}")
        logger.error("Please ensure the file exists in services/search-api/summerization/")
        return False

    logger.info("All required paths validated successfully")
    return True


def save_database_config(total_entries: int, insertion_time: float) -> None:
    """Save database configuration to JSON file"""
    paths = SummerizationDataPaths()
    config = MilvusSummerizationConfig()

    config_data = {
        "milvus_host": config.MILVUS_HOST,
        "milvus_port": config.MILVUS_PORT,
        "database_name": config.DATABASE_NAME,
        "collection_name": config.COLLECTION_NAME,
        "feature_dim": config.FEATURE_DIM,
        "index_type": config.INDEX_TYPE,
        "metric_type": config.METRIC_TYPE,
        "nlist": config.NLIST,
        "total_entries": total_entries,
        "insertion_time_seconds": round(insertion_time, 2),
    }

    try:
        with open(paths.CONFIG_OUTPUT_PATH, "w") as f:
            json.dump(config_data, f, indent=2)
        logger.info(f"Configuration saved to: {paths.CONFIG_OUTPUT_PATH}")
    except Exception as e:
        logger.error(f"Error saving configuration: {e}")


def print_statistics(
    collection: Collection, total_entries: int, insertion_time: float
):
    """Print collection statistics"""
    logger.info("\n" + "=" * 60)
    logger.info("DATABASE STATISTICS")
    logger.info("=" * 60)
    logger.info(f"Collection name: {collection.name}")
    logger.info(f"Total entries: {collection.num_entities}")
    logger.info(f"Expected entries: {total_entries}")
    logger.info(f"Insertion time: {insertion_time:.2f}s")
    logger.info(
        f"Average insertion speed: {total_entries/insertion_time:.2f} entries/s"
    )
    logger.info("=" * 60 + "\n")


def main():
    """Main function to initialize the Milvus database"""
    logger.info("=" * 60)
    logger.info("Milvus Summarization Database Initialization")
    logger.info("=" * 60 + "\n")

    # Validate paths
    logger.info("Step 1: Validating paths...")
    if not validate_paths():
        logger.error("Path validation failed. Exiting.")
        sys.exit(1)
    logger.info("✓ Path validation successful\n")

    # Load data
    logger.info("Step 2: Loading embeddings data...")
    paths = SummerizationDataPaths()
    loader = SummerizationDataLoader()

    embeddings_data = loader.load_embeddings(paths.EMBEDDINGS_FILE)
    if embeddings_data is None:
        logger.error("Failed to load embeddings. Exiting.")
        sys.exit(1)

    if not loader.validate_embedding_data(embeddings_data):
        logger.error("Data validation failed. Exiting.")
        sys.exit(1)
    logger.info("✓ Data loading and validation successful\n")

    # Setup Milvus
    logger.info("Step 3: Setting up Milvus connection...")
    config = MilvusSummerizationConfig()
    manager = MilvusSummerizationManager(config)

    if not manager.setup_connection():
        logger.error("Failed to connect to Milvus. Exiting.")
        sys.exit(1)
    logger.info("✓ Milvus connection established\n")

    # Create database
    logger.info("Step 4: Creating/using database...")
    if not manager.create_database():
        logger.error("Failed to create/use database. Exiting.")
        sys.exit(1)
    logger.info("✓ Database ready\n")

    # Create collection
    logger.info("Step 5: Creating collection...")
    if not manager.create_collection():
        logger.error("Failed to create collection. Exiting.")
        sys.exit(1)
    logger.info("✓ Collection created\n")

    # Insert data
    logger.info("Step 6: Inserting data...")
    processor = SummerizationDataProcessor(manager.collection, config)
    start_time = time.time()

    if not processor.insert_data(embeddings_data):
        logger.error("Failed to insert data. Exiting.")
        sys.exit(1)

    insertion_time = time.time() - start_time
    logger.info("✓ Data insertion completed\n")

    # Create index
    logger.info("Step 7: Creating index...")
    if not manager.create_index():
        logger.error("Failed to create index. Exiting.")
        sys.exit(1)
    logger.info("✓ Index created\n")

    # Load collection
    logger.info("Step 8: Loading collection into memory...")
    if not manager.load_collection():
        logger.error("Failed to load collection. Exiting.")
        sys.exit(1)
    logger.info("✓ Collection loaded\n")

    # Save configuration
    logger.info("Step 9: Saving configuration...")
    save_database_config(len(embeddings_data), insertion_time)
    logger.info("✓ Configuration saved\n")

    # Print statistics
    print_statistics(manager.collection, len(embeddings_data), insertion_time)

    logger.info("=" * 60)
    logger.info("✓ Database initialization completed successfully!")
    logger.info("=" * 60)
    logger.info(f"\nYou can now use the collection '{config.COLLECTION_NAME}' for search queries.")
    logger.info("Run the search API service to start querying the database.")


if __name__ == "__main__":
    main()
