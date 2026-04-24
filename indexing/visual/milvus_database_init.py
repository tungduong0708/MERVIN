#!/usr/bin/env python3
"""
Milvus Database Initialization for AIC Challenge 2025

This script initializes a Milvus vector database using PE-Core-bigG-14-448 feature embeddings
extracted from keyframes. The database is optimized for VBS-style text search challenges.

Features:
- Feature Dimension: 1280 (PE-Core-bigG-14-448)
- Data Structure: Organized by L*/K* batches, then by video, then by keyframe
- Supports both L21-L30 and K01-K20 batches
- Optimized for cosine similarity search
- Batch processing for memory efficiency
- Comprehensive error handling and logging

Usage:
    python milvus_database_init.py

Author: AIC Challenge 2025 Team
Date: August 2025
Updated: September 2025 (Added K* batch support)
"""

import os
import sys
import numpy as np
import json
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from tqdm import tqdm
import time

# Milvus imports
try:
    from pymilvus import (
        connections, db, Collection, CollectionSchema, 
        FieldSchema, DataType, utility
    )
except ImportError:
    print("❌ Error: pymilvus not installed. Please run: pip install pymilvus")
    sys.exit(1)

# Configuration
class MilvusConfig:
    """Milvus database configuration"""
    MILVUS_HOST = "localhost"
    MILVUS_PORT = "19530"
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "pe_features"
    FEATURE_DIM = 1280
    INDEX_TYPE = "IVF_FLAT"
    METRIC_TYPE = "COSINE"
    NLIST = 2048  # Number of cluster units for index
    BATCH_SIZE = 1000  # Records per batch for insertion

class DataPaths:
    """Data paths configuration"""
    BASE_DIR = Path("f:/Repositories/AIC-HCMC-2025")
    PE_FEATURES_PATH = BASE_DIR / "data" / "PE-Core-bigG-14-448"
    KEYFRAMES_PATH = BASE_DIR / "data" / "Keyframes"
    # Output config to the indexing/visual directory
    CONFIG_OUTPUT_PATH = Path(__file__).parent / "milvus_config.json"

# Setup logging
def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('milvus_init.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

class FeatureLoader:
    """Handles loading and processing of PE feature files"""
    
    @staticmethod
    def load_feature_vector(feature_path: str) -> Optional[np.ndarray]:
        """Load a single feature vector from .npy file"""
        try:
            feature = np.load(feature_path)
            return feature.astype(np.float32)  # Milvus prefers float32
        except Exception as e:
            logger.error(f"Error loading feature from {feature_path}: {e}")
            return None
    
    @staticmethod
    def parse_keyframe_metadata(feature_path: str) -> Dict:
        """Parse metadata from feature file path (supports both L* and K* batches)"""
        path_parts = Path(feature_path).parts
        
        # Extract batch (L21, L22, K01, K02, etc.)
        batch = None
        video_id = None
        
        for part in path_parts:
            # Check for L* or K* batch patterns
            if (part.startswith('L') or part.startswith('K')) and len(part) == 3:  # L21, L22, K01, K02, etc.
                batch = part
            elif (part.startswith('L') or part.startswith('K')) and '_V' in part:  # L21_V001, K01_V001, etc.
                video_id = part
                break
        
        # Extract keyframe number from filename
        keyframe_filename = Path(feature_path).stem
        
        # Create a unique keyframe ID
        keyframe_id = f"{video_id}_{keyframe_filename}" if video_id else keyframe_filename
        
        return {
            'keyframe_id': keyframe_id,
            'batch': batch,
            'video_id': video_id,
            'keyframe_number': int(keyframe_filename) if keyframe_filename.isdigit() else keyframe_filename,
            'feature_path': str(feature_path)
        }
    
    @staticmethod
    def get_all_feature_files(base_path: Path) -> List[str]:
        """Get all .npy feature files from the PE-Core directory (both L* and K* batches)"""
        feature_files = []
        
        logger.info(f"Scanning for feature files in: {base_path}")
        
        # Process both L* and K* batch directories
        batch_patterns = ["L*", "K*"]
        total_batches = 0
        
        for pattern in batch_patterns:
            batch_dirs = sorted(base_path.glob(pattern))
            logger.info(f"Found {len(batch_dirs)} {pattern} batch directories: {[d.name for d in batch_dirs]}")
            
            for batch_dir in batch_dirs:
                if batch_dir.is_dir():
                    logger.info(f"Processing batch: {batch_dir.name}")
                    batch_files = 0
                    
                    for video_dir in sorted(batch_dir.glob("*_V*")):
                        if video_dir.is_dir():
                            video_features = list(video_dir.glob("*.npy"))
                            feature_files.extend([str(f) for f in video_features])
                            batch_files += len(video_features)
                            
                            if len(video_features) > 0:
                                logger.debug(f"  {video_dir.name}: {len(video_features)} features")
                    
                    logger.info(f"  Total in {batch_dir.name}: {batch_files} features")
                    total_batches += 1
        
        logger.info(f"Processed {total_batches} total batches")
        logger.info(f"Total feature files found: {len(feature_files)}")
        return sorted(feature_files)

class MilvusManager:
    """Manages Milvus database operations"""
    
    def __init__(self, config: MilvusConfig):
        self.config = config
        self.collection = None
    
    def setup_connection(self) -> bool:
        """Setup connection to Milvus server"""
        try:
            connections.connect("default", host=self.config.MILVUS_HOST, port=self.config.MILVUS_PORT)
            logger.info(f"Connected to Milvus at {self.config.MILVUS_HOST}:{self.config.MILVUS_PORT}")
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
                logger.info(f"Database '{self.config.DATABASE_NAME}' created successfully")
            else:
                logger.info(f"Database '{self.config.DATABASE_NAME}' already exists")
            
            # Connect to the database
            db.using_database(self.config.DATABASE_NAME)
            return True
        except Exception as e:
            logger.error(f"Error creating/connecting to database: {e}")
            return False
    
    def create_collection_schema(self) -> CollectionSchema:
        """Create collection schema for PE features"""
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(name="keyframe_id", dtype=DataType.VARCHAR, max_length=100),
            FieldSchema(name="batch", dtype=DataType.VARCHAR, max_length=10),
            FieldSchema(name="video_id", dtype=DataType.VARCHAR, max_length=50),
            FieldSchema(name="keyframe_number", dtype=DataType.INT64),
            FieldSchema(name="keyframe_path", dtype=DataType.VARCHAR, max_length=500),
            FieldSchema(name="feature_path", dtype=DataType.VARCHAR, max_length=500),
            FieldSchema(name="pe_features", dtype=DataType.FLOAT_VECTOR, dim=self.config.FEATURE_DIM)
        ]
        
        schema = CollectionSchema(
            fields=fields,
            description="PE-Core-bigG-14-448 features for AIC Challenge 2025 - VBS Search Ready (L*/K* batches)"
        )
        
        return schema
    
    def create_collection(self) -> Optional[Collection]:
        """Create collection with proper schema"""
        try:
            # Drop existing collection if it exists
            if utility.has_collection(self.config.COLLECTION_NAME):
                logger.warning(f"Collection '{self.config.COLLECTION_NAME}' already exists. Dropping it...")
                utility.drop_collection(self.config.COLLECTION_NAME)
                logger.info("Existing collection dropped")
            
            # Create new collection
            schema = self.create_collection_schema()
            collection = Collection(name=self.config.COLLECTION_NAME, schema=schema)
            logger.info(f"Collection '{self.config.COLLECTION_NAME}' created successfully")
            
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
                "params": {"nlist": self.config.NLIST}
            }
            
            collection.create_index(
                field_name="pe_features",
                index_params=index_params
            )
            
            logger.info(f"Index created: {self.config.INDEX_TYPE} with {self.config.METRIC_TYPE} metric")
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

class DataProcessor:
    """Processes and inserts feature data into Milvus"""
    
    def __init__(self, keyframes_path: Path):
        self.keyframes_path = keyframes_path
        self.feature_loader = FeatureLoader()
    
    def prepare_data_batch(self, feature_files: List[str], start_idx: int, batch_size: int) -> Optional[List]:
        """Prepare a batch of data for insertion"""
        end_idx = min(start_idx + batch_size, len(feature_files))
        batch_files = feature_files[start_idx:end_idx]
        
        # Prepare batch data in Milvus format
        batch_data = []
        
        for feature_file in batch_files:
            try:
                # Load feature vector
                feature_vector = self.feature_loader.load_feature_vector(feature_file)
                if feature_vector is None:
                    continue
                
                # Parse metadata
                metadata = self.feature_loader.parse_keyframe_metadata(feature_file)
                
                # Create corresponding keyframe path
                keyframe_path = self._get_keyframe_path(feature_file)
                
                # Create entity for this feature
                entity = [
                    metadata['keyframe_id'],     # keyframe_id
                    metadata['batch'],           # batch
                    metadata['video_id'],        # video_id
                    metadata['keyframe_number'], # keyframe_number
                    keyframe_path,               # keyframe_path
                    metadata['feature_path'],    # feature_path
                    feature_vector.tolist()      # pe_features
                ]
                
                batch_data.append(entity)
                
            except Exception as e:
                logger.error(f"Error processing {feature_file}: {e}")
                continue
        
        if not batch_data:
            return None
        
        # Transpose data for Milvus format (column-oriented)
        transposed_data = [
            [entity[0] for entity in batch_data],  # keyframe_id values
            [entity[1] for entity in batch_data],  # batch values
            [entity[2] for entity in batch_data],  # video_id values
            [entity[3] for entity in batch_data],  # keyframe_number values
            [entity[4] for entity in batch_data],  # keyframe_path values
            [entity[5] for entity in batch_data],  # feature_path values
            [entity[6] for entity in batch_data]   # pe_features values
        ]
        
        return transposed_data
    
    def _get_keyframe_path(self, feature_path: str) -> str:
        """Get corresponding keyframe image path from feature path (supports both L* and K* batches)"""
        # Convert feature path to keyframe path
        # Examples: 
        #   data/PE-Core-bigG-14-448/L21/L21_V001/123.npy -> data/renamed_keyframes/L21/L21_V001/123.jpg
        #   data/PE-Core-bigG-14-448/K01/K01_V001/456.npy -> data/renamed_keyframes/K01/K01_V001/456.jpg
        feature_path_obj = Path(feature_path)
        relative_path = feature_path_obj.relative_to(DataPaths.PE_FEATURES_PATH)
        
        # Change extension from .npy to .jpg
        keyframe_relative = relative_path.with_suffix('.jpg')
        keyframe_full_path = self.keyframes_path / keyframe_relative
        
        return str(keyframe_full_path)
    
    def insert_all_features(self, collection: Collection, feature_files: List[str]) -> int:
        """Insert all feature data into Milvus collection with batch processing"""
        total_inserted = 0
        total_batches = (len(feature_files) + MilvusConfig.BATCH_SIZE - 1) // MilvusConfig.BATCH_SIZE
        
        logger.info(f"Starting insertion of {len(feature_files)} features in {total_batches} batches")
        
        try:
            with tqdm(total=len(feature_files), desc="Inserting features") as pbar:
                for batch_idx in range(total_batches):
                    start_idx = batch_idx * MilvusConfig.BATCH_SIZE
                    
                    # Prepare batch data
                    batch_data = self.prepare_data_batch(feature_files, start_idx, MilvusConfig.BATCH_SIZE)
                    
                    if batch_data is None:
                        logger.warning(f"Batch {batch_idx + 1} is empty, skipping")
                        continue
                    
                    # Insert batch
                    try:
                        mr = collection.insert(batch_data)
                        batch_size = len(batch_data[0])  # Number of records in this batch
                        total_inserted += batch_size
                        
                        logger.info(f"Batch {batch_idx + 1}/{total_batches}: {batch_size} records inserted")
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
    logger.info("Validating data paths...")
    
    if not DataPaths.PE_FEATURES_PATH.exists():
        logger.error(f"PE features path not found: {DataPaths.PE_FEATURES_PATH}")
        return False
    
    if not DataPaths.KEYFRAMES_PATH.exists():
        logger.error(f"Keyframes path not found: {DataPaths.KEYFRAMES_PATH}")
        return False
    
    # Check if we have any L* or K* batch directories
    l_batch_dirs = list(DataPaths.PE_FEATURES_PATH.glob("L*"))
    k_batch_dirs = list(DataPaths.PE_FEATURES_PATH.glob("K*"))
    all_batch_dirs = l_batch_dirs + k_batch_dirs
    
    if not all_batch_dirs:
        logger.error(f"No L* or K* batch directories found in {DataPaths.PE_FEATURES_PATH}")
        return False
    
    logger.info(f"Found {len(l_batch_dirs)} L* batch directories: {[d.name for d in l_batch_dirs]}")
    logger.info(f"Found {len(k_batch_dirs)} K* batch directories: {[d.name for d in k_batch_dirs]}")
    logger.info(f"Total {len(all_batch_dirs)} batch directories to process")
    return True

def save_database_config(total_features: int, insertion_time: float) -> None:
    """Save database configuration for future use"""
    config = {
        'milvus_host': MilvusConfig.MILVUS_HOST,
        'milvus_port': MilvusConfig.MILVUS_PORT,
        'database_name': MilvusConfig.DATABASE_NAME,
        'collection_name': MilvusConfig.COLLECTION_NAME,
        'feature_dim': MilvusConfig.FEATURE_DIM,
        'index_type': MilvusConfig.INDEX_TYPE,
        'metric_type': MilvusConfig.METRIC_TYPE,
        'total_features': total_features,
        'pe_features_path': str(DataPaths.PE_FEATURES_PATH),
        'keyframes_path': str(DataPaths.KEYFRAMES_PATH),
        'creation_date': time.strftime('%Y-%m-%d %H:%M:%S'),
        'insertion_time_seconds': insertion_time,
        'nlist': MilvusConfig.NLIST,
        'batch_size': MilvusConfig.BATCH_SIZE
    }
    
    # Ensure output directory exists
    DataPaths.CONFIG_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    with open(DataPaths.CONFIG_OUTPUT_PATH, 'w') as f:
        json.dump(config, f, indent=2)
    
    logger.info(f"Configuration saved to: {DataPaths.CONFIG_OUTPUT_PATH}")

def print_statistics(collection: Collection, total_files: int, insertion_time: float):
    """Print final database statistics"""
    print("\n" + "="*80)
    print("🎉 MILVUS DATABASE INITIALIZATION COMPLETED")
    print("="*80)
    print(f"📊 Database Name: {MilvusConfig.DATABASE_NAME}")
    print(f"📦 Collection Name: {MilvusConfig.COLLECTION_NAME}")
    print(f"📏 Vector Dimension: {MilvusConfig.FEATURE_DIM}")
    print(f"🔍 Index Type: {MilvusConfig.INDEX_TYPE}")
    print(f"📐 Metric Type: {MilvusConfig.METRIC_TYPE}")
    print(f"📁 Total Feature Files: {total_files:,}")
    print(f"💾 Entities in Database: {collection.num_entities:,}")
    print(f"⏱️ Insertion Time: {insertion_time:.2f} seconds")
    print(f"🚀 Processing Rate: {collection.num_entities/insertion_time:.1f} features/second")
    print("="*80)
    print("✅ Database is ready for VBS-style text search!")
    print("🔗 Use a separate search script to query this database")
    print("="*80)

def main():
    """Main function to initialize Milvus database"""
    print("🚀 AIC Challenge 2025 - Milvus Database Initialization")
    print("="*60)
    
    # Step 1: Validate paths
    if not validate_paths():
        logger.error("Path validation failed. Exiting.")
        return False
    
    # Step 2: Get all feature files
    logger.info("Scanning for feature files...")
    feature_loader = FeatureLoader()
    all_feature_files = feature_loader.get_all_feature_files(DataPaths.PE_FEATURES_PATH)
    
    if not all_feature_files:
        logger.error("No feature files found. Exiting.")
        return False
    
    # Step 3: Setup Milvus connection
    milvus_manager = MilvusManager(MilvusConfig())
    
    if not milvus_manager.setup_connection():
        logger.error("Failed to connect to Milvus. Exiting.")
        return False
    
    # Step 4: Create database
    if not milvus_manager.create_database():
        logger.error("Failed to create database. Exiting.")
        return False
    
    # Step 5: Create collection
    collection = milvus_manager.create_collection()
    if collection is None:
        logger.error("Failed to create collection. Exiting.")
        return False
    
    # Step 6: Insert data
    logger.info("Starting data insertion...")
    data_processor = DataProcessor(DataPaths.KEYFRAMES_PATH)
    
    start_time = time.time()
    total_inserted = data_processor.insert_all_features(collection, all_feature_files)
    insertion_time = time.time() - start_time
    
    if total_inserted == 0:
        logger.error("No data was inserted. Exiting.")
        return False
    
    # Step 7: Create index
    logger.info("Creating search index...")
    if not milvus_manager.create_index(collection):
        logger.error("Failed to create index")
        return False
    
    # Step 8: Load collection into memory
    logger.info("Loading collection into memory...")
    if not milvus_manager.load_collection(collection):
        logger.error("Failed to load collection")
        return False
    
    # Step 9: Save configuration and print statistics
    save_database_config(len(all_feature_files), insertion_time)
    print_statistics(collection, len(all_feature_files), insertion_time)
    
    # Step 10: Quick validation
    logger.info("Performing quick validation...")
    try:
        # Test basic search functionality
        sample_vector = np.random.rand(MilvusConfig.FEATURE_DIM).astype(np.float32)
        search_params = {"metric_type": MilvusConfig.METRIC_TYPE, "params": {"nprobe": 10}}
        
        test_results = collection.search(
            data=[sample_vector.tolist()],
            anns_field="pe_features",
            param=search_params,
            limit=5,
            output_fields=["keyframe_id", "batch", "video_id"]
        )
        
        if test_results and len(test_results[0]) > 0:
            logger.info("✅ Database validation successful - search functionality working")
        else:
            logger.warning("⚠️ Database validation: No search results returned")
            
    except Exception as e:
        logger.error(f"Database validation failed: {e}")
    
    logger.info("🎯 Database initialization completed successfully!")
    return True

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n✅ Database initialization completed successfully!")
            print("🎯 Ready for VBS Challenge text search applications")
            sys.exit(0)
        else:
            print("\n❌ Database initialization failed!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
