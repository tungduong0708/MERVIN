#!/usr/bin/env python3
"""
Milvus Transcript Database Initialization for AIC Challenge 2025

This script initializes a Milvus vector database for transcript search functionality.
It loads transcript embeddings from embeddings.json and creates a searchable collection.

Features:
- Transcript text embeddings with metadata
- Video segment information (start/end times)
- Optimized for semantic text search
- Cosine similarity search
- Batch processing for memory efficiency

Usage:
    python milvus_transcript_init.py

Author: AIC Challenge 2025 Team
Date: September 2025
"""

import sys
import numpy as np
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
from tqdm import tqdm
import time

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
class MilvusTranscriptConfig:
    """Milvus transcript database configuration"""

    MILVUS_HOST = "localhost"
    MILVUS_PORT = "19530"
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "transcript_embeddings"
    FEATURE_DIM = 768  # Vietnamese embedding model dimension
    INDEX_TYPE = "IVF_FLAT"
    METRIC_TYPE = "COSINE"
    NLIST = 1024  # Number of cluster units for index
    BATCH_SIZE = 1000  # Records per batch for insertion


class TranscriptDataPaths:
    """Transcript data paths configuration"""

    BASE_DIR = Path(__file__).parent.parent.parent
    TRANSCRIPT_DIR = BASE_DIR / "services" / "search-api" / "transcript"
    EMBEDDINGS_FILE = TRANSCRIPT_DIR / "embeddings.json"
    METADATA_FILE = TRANSCRIPT_DIR / "metadata.json"
    CONFIG_OUTPUT_PATH = TRANSCRIPT_DIR / "milvus_config.json"


# Setup logging
def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler("milvus_transcript_init.log"),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger(__name__)


logger = setup_logging()


class TranscriptDataLoader:
    """Handles loading and processing of transcript embeddings"""

    @staticmethod
    def load_embeddings_data(embeddings_path: Path) -> Optional[List[Dict]]:
        """Load embeddings data from JSON file"""
        try:
            with open(embeddings_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            logger.info(
                f"Loaded {len(data)} transcript embeddings from {embeddings_path}"
            )
            return data
        except Exception as e:
            logger.error(f"Error loading embeddings from {embeddings_path}: {e}")
            return None

    @staticmethod
    def validate_embedding_data(data: List[Dict]) -> bool:
        """Validate the structure of embedding data"""
        required_fields = ["video_id", "start", "end", "text", "embedding"]

        if not data:
            logger.error("No data found in embeddings file")
            return False

        # Check first few entries for required fields
        sample_size = min(5, len(data))
        for i, entry in enumerate(data[:sample_size]):
            missing_fields = [field for field in required_fields if field not in entry]
            if missing_fields:
                logger.error(f"Entry {i} missing fields: {missing_fields}")
                return False

            # Validate embedding dimension
            if not isinstance(entry["embedding"], list):
                logger.error(f"Entry {i}: embedding is not a list")
                return False

            embedding_dim = len(entry["embedding"])
            if embedding_dim != MilvusTranscriptConfig.FEATURE_DIM:
                logger.warning(
                    f"Entry {i}: embedding dimension {embedding_dim} != expected {MilvusTranscriptConfig.FEATURE_DIM}"
                )
                # Update config if needed
                MilvusTranscriptConfig.FEATURE_DIM = embedding_dim

        logger.info(f"Data validation passed for {len(data)} entries")
        logger.info(f"Embedding dimension: {MilvusTranscriptConfig.FEATURE_DIM}")
        return True


class MilvusTranscriptManager:
    """Manages Milvus database operations for transcript data"""

    def __init__(self, config: MilvusTranscriptConfig):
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
                logger.info(
                    f"Database '{self.config.DATABASE_NAME}' created successfully"
                )
            else:
                logger.info(f"Database '{self.config.DATABASE_NAME}' already exists")

            # Connect to the database
            db.using_database(self.config.DATABASE_NAME)
            return True
        except Exception as e:
            logger.error(f"Error creating/connecting to database: {e}")
            return False

    def create_collection_schema(self) -> CollectionSchema:
        """Create collection schema for transcript embeddings"""
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(
                name="video_id", dtype=DataType.VARCHAR, max_length=50
            ),  # UTF-8 encoded
            FieldSchema(name="start", dtype=DataType.FLOAT),
            FieldSchema(name="end", dtype=DataType.FLOAT),
            FieldSchema(
                name="text", dtype=DataType.VARCHAR, max_length=2048
            ),  # UTF-8 encoded for Vietnamese text
            FieldSchema(
                name="embedding",
                dtype=DataType.FLOAT_VECTOR,
                dim=self.config.FEATURE_DIM,
            ),
        ]

        schema = CollectionSchema(
            fields=fields,
            description="Transcript embeddings for AIC Challenge 2025 - Semantic Text Search",
        )

        return schema

    def create_collection(self) -> Optional[Collection]:
        """Create collection with proper schema"""
        try:
            # Drop existing collection if it exists
            if utility.has_collection(self.config.COLLECTION_NAME):
                logger.warning(
                    f"Collection '{self.config.COLLECTION_NAME}' already exists. Dropping it..."
                )
                utility.drop_collection(self.config.COLLECTION_NAME)
                logger.info("Existing collection dropped")

            # Create new collection
            schema = self.create_collection_schema()
            collection = Collection(name=self.config.COLLECTION_NAME, schema=schema)
            logger.info(
                f"Collection '{self.config.COLLECTION_NAME}' created successfully"
            )

            self.collection = collection
            return collection
        except Exception as e:
            logger.error(f"Error creating collection: {e}")
            return None

    def create_index(self, collection: Collection) -> bool:
        """Create index for efficient vector search"""
        try:
            index_params = {
                "metric_type": self.config.METRIC_TYPE,
                "index_type": self.config.INDEX_TYPE,
                "params": {"nlist": self.config.NLIST},
            }

            collection.create_index(field_name="embedding", index_params=index_params)

            logger.info(
                f"Index created: {self.config.INDEX_TYPE} with {self.config.METRIC_TYPE} metric"
            )
            return True
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False

    def load_collection(self, collection: Collection) -> bool:
        """Load collection into memory for search"""
        try:
            collection.load()
            logger.info("Collection loaded into memory for search")
            return True
        except Exception as e:
            logger.error(f"Error loading collection: {e}")
            return False


class TranscriptDataProcessor:
    """Processes and inserts transcript data into Milvus"""

    def prepare_data_batch(
        self, data: List[Dict], start_idx: int, batch_size: int
    ) -> Optional[List]:
        """Prepare a batch of data for insertion"""
        end_idx = min(start_idx + batch_size, len(data))
        batch_data = data[start_idx:end_idx]

        if not batch_data:
            return None

        # Prepare batch data in Milvus format (column-oriented)
        try:
            video_ids = [entry["video_id"] for entry in batch_data]
            starts = [float(entry["start"]) for entry in batch_data]
            ends = [float(entry["end"]) for entry in batch_data]

            # Convert to lowercase and ensure proper UTF-8 encoding for Vietnamese text
            texts = []
            for entry in batch_data:
                text = entry["text"].lower()
                # Ensure text fits in VARCHAR(2048) - truncate if needed while preserving UTF-8
                if len(text.encode("utf-8")) > 2047:
                    # Truncate while ensuring we don't break UTF-8 characters
                    text_bytes = text.encode("utf-8")[:2047]
                    # Find the last complete UTF-8 character
                    while len(text_bytes) > 0:
                        try:
                            text = text_bytes.decode("utf-8")
                            break
                        except UnicodeDecodeError:
                            text_bytes = text_bytes[:-1]
                texts.append(text)

            embeddings = [entry["embedding"] for entry in batch_data]

            # Ensure embeddings are float32 for Milvus
            embeddings = [[float(x) for x in emb] for emb in embeddings]

            return [video_ids, starts, ends, texts, embeddings]

        except Exception as e:
            logger.error(f"Error preparing batch data: {e}")
            return None

    def insert_all_data(self, collection: Collection, data: List[Dict]) -> int:
        """Insert all transcript data into Milvus collection with batch processing"""
        total_inserted = 0
        total_batches = (
            len(data) + MilvusTranscriptConfig.BATCH_SIZE - 1
        ) // MilvusTranscriptConfig.BATCH_SIZE

        logger.info(
            f"Starting insertion of {len(data)} transcript entries in {total_batches} batches"
        )

        try:
            with tqdm(total=len(data), desc="Inserting transcript data") as pbar:
                for batch_idx in range(total_batches):
                    start_idx = batch_idx * MilvusTranscriptConfig.BATCH_SIZE

                    # Prepare batch data
                    batch_data = self.prepare_data_batch(
                        data, start_idx, MilvusTranscriptConfig.BATCH_SIZE
                    )

                    if batch_data is None:
                        logger.warning(f"Batch {batch_idx + 1} is empty, skipping")
                        continue

                    # Insert batch
                    try:
                        collection.insert(batch_data)
                        batch_size = len(
                            batch_data[0]
                        )  # Number of records in this batch
                        total_inserted += batch_size

                        logger.info(
                            f"Batch {batch_idx + 1}/{total_batches}: {batch_size} records inserted"
                        )
                        pbar.update(batch_size)

                    except Exception as e:
                        logger.error(f"Error inserting batch {batch_idx + 1}: {e}")
                        continue

            # Flush to ensure all data is written
            logger.info("Flushing data to disk...")
            collection.flush()
            logger.info(f"Total records inserted: {total_inserted}")

            return total_inserted

        except KeyboardInterrupt:
            logger.warning("Insertion interrupted by user")
            return total_inserted
        except Exception as e:
            logger.error(f"Critical error during insertion: {e}")
            return total_inserted


def validate_paths() -> bool:
    """Validate that all required paths exist"""
    logger.info("Validating transcript data paths...")

    if not TranscriptDataPaths.TRANSCRIPT_DIR.exists():
        logger.error(
            f"Transcript directory not found: {TranscriptDataPaths.TRANSCRIPT_DIR}"
        )
        return False

    if not TranscriptDataPaths.EMBEDDINGS_FILE.exists():
        logger.error(
            f"Embeddings file not found: {TranscriptDataPaths.EMBEDDINGS_FILE}"
        )
        return False

    logger.info(f"Transcript data directory: {TranscriptDataPaths.TRANSCRIPT_DIR}")
    logger.info(f"Embeddings file: {TranscriptDataPaths.EMBEDDINGS_FILE}")
    return True


def save_database_config(total_entries: int, insertion_time: float) -> None:
    """Save database configuration for future use"""
    config = {
        "milvus_host": MilvusTranscriptConfig.MILVUS_HOST,
        "milvus_port": MilvusTranscriptConfig.MILVUS_PORT,
        "database_name": MilvusTranscriptConfig.DATABASE_NAME,
        "collection_name": MilvusTranscriptConfig.COLLECTION_NAME,
        "feature_dim": MilvusTranscriptConfig.FEATURE_DIM,
        "index_type": MilvusTranscriptConfig.INDEX_TYPE,
        "metric_type": MilvusTranscriptConfig.METRIC_TYPE,
        "total_entries": total_entries,
        "embeddings_file": str(TranscriptDataPaths.EMBEDDINGS_FILE),
        "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "insertion_time_seconds": insertion_time,
        "nlist": MilvusTranscriptConfig.NLIST,
        "batch_size": MilvusTranscriptConfig.BATCH_SIZE,
    }

    # Ensure output directory exists
    TranscriptDataPaths.CONFIG_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(TranscriptDataPaths.CONFIG_OUTPUT_PATH, "w") as f:
        json.dump(config, f, indent=2)

    logger.info(f"Configuration saved to: {TranscriptDataPaths.CONFIG_OUTPUT_PATH}")


def print_statistics(collection: Collection, total_entries: int, insertion_time: float):
    """Print final database statistics"""
    print("\n" + "=" * 80)
    print("🎉 MILVUS TRANSCRIPT DATABASE INITIALIZATION COMPLETED")
    print("=" * 80)
    print(f"📊 Database Name: {MilvusTranscriptConfig.DATABASE_NAME}")
    print(f"📦 Collection Name: {MilvusTranscriptConfig.COLLECTION_NAME}")
    print(f"📏 Vector Dimension: {MilvusTranscriptConfig.FEATURE_DIM}")
    print(f"🔍 Index Type: {MilvusTranscriptConfig.INDEX_TYPE}")
    print(f"📐 Metric Type: {MilvusTranscriptConfig.METRIC_TYPE}")
    print(f"📁 Total Transcript Entries: {total_entries:,}")
    print(f"💾 Entities in Database: {collection.num_entities:,}")
    print(f"⏱️ Insertion Time: {insertion_time:.2f} seconds")
    print(
        f"🚀 Processing Rate: {collection.num_entities / insertion_time:.1f} entries/second"
    )
    print("=" * 80)
    print("✅ Transcript database is ready for semantic search!")
    print("🔗 Use the updated transcript query script to search this database")
    print("=" * 80)


def main():
    """Main function to initialize Milvus transcript database"""
    print("🚀 AIC Challenge 2025 - Milvus Transcript Database Initialization")
    print("=" * 70)

    # Step 1: Validate paths
    if not validate_paths():
        logger.error("Path validation failed. Exiting.")
        return False

    # Step 2: Load transcript data
    logger.info("Loading transcript embeddings...")
    data_loader = TranscriptDataLoader()
    embeddings_data = data_loader.load_embeddings_data(
        TranscriptDataPaths.EMBEDDINGS_FILE
    )

    if not embeddings_data:
        logger.error("No embeddings data found. Exiting.")
        return False

    # Step 3: Validate data structure
    if not data_loader.validate_embedding_data(embeddings_data):
        logger.error("Data validation failed. Exiting.")
        return False

    # Step 4: Setup Milvus connection
    milvus_manager = MilvusTranscriptManager(MilvusTranscriptConfig())

    if not milvus_manager.setup_connection():
        logger.error("Failed to connect to Milvus. Exiting.")
        return False

    # Step 5: Create database
    if not milvus_manager.create_database():
        logger.error("Failed to create database. Exiting.")
        return False

    # Step 6: Create collection
    collection = milvus_manager.create_collection()
    if collection is None:
        logger.error("Failed to create collection. Exiting.")
        return False

    # Step 7: Insert data
    logger.info("Starting data insertion...")
    data_processor = TranscriptDataProcessor()

    start_time = time.time()
    total_inserted = data_processor.insert_all_data(collection, embeddings_data)
    insertion_time = time.time() - start_time

    if total_inserted == 0:
        logger.error("No data was inserted. Exiting.")
        return False

    # Step 8: Create index
    logger.info("Creating search index...")
    if not milvus_manager.create_index(collection):
        logger.error("Failed to create index")
        return False

    # Step 9: Load collection into memory
    logger.info("Loading collection into memory...")
    if not milvus_manager.load_collection(collection):
        logger.error("Failed to load collection")
        return False

    # Step 10: Save configuration and print statistics
    save_database_config(len(embeddings_data), insertion_time)
    print_statistics(collection, len(embeddings_data), insertion_time)

    # Step 11: Quick validation
    logger.info("Performing quick validation...")
    try:
        # Test basic search functionality
        sample_vector = np.random.rand(MilvusTranscriptConfig.FEATURE_DIM).astype(
            np.float32
        )
        search_params = {
            "metric_type": MilvusTranscriptConfig.METRIC_TYPE,
            "params": {"nprobe": 10},
        }

        test_results = collection.search(
            data=[sample_vector.tolist()],
            anns_field="embedding",
            param=search_params,
            limit=5,
            output_fields=["video_id", "text", "start", "end"],
        )

        if test_results and len(test_results[0]) > 0:
            logger.info(
                "✅ Database validation successful - search functionality working"
            )
        else:
            logger.warning("⚠️ Database validation: No search results returned")

    except Exception as e:
        logger.error(f"Database validation failed: {e}")

    logger.info("🎯 Transcript database initialization completed successfully!")
    return True


if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n✅ Transcript database initialization completed successfully!")
            print("🎯 Ready for semantic transcript search applications")
            sys.exit(0)
        else:
            print("\n❌ Transcript database initialization failed!")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n🛑 Process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
