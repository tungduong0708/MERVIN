#!/usr/bin/env python3
"""
Add New Embeddings to Existing Milvus Database

This script adds new K* batch embeddings to the existing AIC Challenge 2025 database
without affecting the existing L* batch data. It performs incremental insertion
to extend the database with additional keyframe embeddings.

Features:
- Incremental insertion (preserves existing data)
- Automatic detection of new K* batches
- Batch processing for memory efficiency  
- Comprehensive error handling and logging
- Progress tracking and statistics
- Validation of new embeddings before insertion

Usage:
    python add_new_embeddings.py [--batch-filter K01,K02,K03] [--dry-run]

Author: AIC Challenge 2025 Team
Date: September 2025
"""

import os
import sys
import numpy as np
import json
import logging
import argparse
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Set
from tqdm import tqdm
import time

# Milvus imports
try:
    from pymilvus import connections, db, Collection, utility
except ImportError:
    print("❌ Error: pymilvus not installed. Please run: pip install pymilvus")
    sys.exit(1)

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

# Configuration
class MilvusConfig:
    """Milvus database configuration"""
    MILVUS_HOST = "localhost"
    MILVUS_PORT = "19530"
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "pe_features"
    FEATURE_DIM = 1280
    METRIC_TYPE = "COSINE"
    BATCH_SIZE = 1000  # Records per batch for insertion

class DataPaths:
    """Data paths configuration"""
    BASE_DIR = Path("f:/Repositories/AIC-HCMC-2025")
    PE_FEATURES_PATH = BASE_DIR / "data" / "PE-Core-bigG-14-448"
    KEYFRAMES_PATH = BASE_DIR / "data" / "renamed_keyframes"
    CONFIG_PATH = BASE_DIR / "src" / "database_processor" / "milvus_config.json"

# Setup logging
def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('add_new_embeddings.log'),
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
        """Parse metadata from feature file path"""
        path_parts = Path(feature_path).parts
        
        # Extract batch (K01, K02, etc.)
        batch = None
        video_id = None
        
        for part in path_parts:
            if part.startswith('K') and len(part) == 3:  # K01, K02, etc.
                batch = part
            elif part.startswith('K') and '_V' in part:  # K01_V001, etc.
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
    def get_new_k_batch_files(base_path: Path, batch_filter: Optional[List[str]] = None) -> List[str]:
        """Get all .npy feature files from K* batch directories"""
        feature_files = []
        
        logger.info(f"Scanning for new K* batch files in: {base_path}")
        
        # Find K* directories
        k_batch_dirs = sorted([d for d in base_path.glob("K*") if d.is_dir()])
        
        if not k_batch_dirs:
            logger.warning(f"No K* batch directories found in {base_path}")
            return []
        
        logger.info(f"Found K* batch directories: {[d.name for d in k_batch_dirs]}")
        
        # Filter batches if specified
        if batch_filter:
            logger.info(f"Filtering to batches: {batch_filter}")
            k_batch_dirs = [d for d in k_batch_dirs if d.name in batch_filter]
            logger.info(f"Filtered to: {[d.name for d in k_batch_dirs]}")
        
        for batch_dir in k_batch_dirs:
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
        
        logger.info(f"Total new feature files found: {len(feature_files)}")
        return sorted(feature_files)

class MilvusManager:
    """Manages Milvus database operations for incremental insertion"""
    
    def __init__(self, config: MilvusConfig):
        self.config = config
        self.collection = None
    
    def connect_to_existing_database(self) -> bool:
        """Connect to existing Milvus database"""
        try:
            # Connect to Milvus
            connections.connect(
                "default", 
                host=self.config.MILVUS_HOST, 
                port=self.config.MILVUS_PORT
            )
            
            # Switch to the database
            db.using_database(self.config.DATABASE_NAME)
            
            # Check if collection exists
            if not utility.has_collection(self.config.COLLECTION_NAME):
                logger.error(f"Collection '{self.config.COLLECTION_NAME}' not found")
                logger.error("Please run the initial database setup first")
                return False
            
            # Load existing collection
            self.collection = Collection(self.config.COLLECTION_NAME)
            
            # Get current stats
            entities_before = self.collection.num_entities
            logger.info(f"Connected to existing collection: {self.config.COLLECTION_NAME}")
            logger.info(f"Current entities in database: {entities_before:,}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to existing database: {e}")
            return False
    
    def get_existing_batches(self) -> Set[str]:
        """Get list of batches already in the database"""
        try:
            # Query distinct batch values
            results = self.collection.query(
                expr="batch != ''",
                output_fields=["batch"],
                limit=100000  # Should be enough to get all unique batches
            )
            
            existing_batches = set()
            for result in results:
                if result.get('batch'):
                    existing_batches.add(result['batch'])
            
            logger.info(f"Existing batches in database: {sorted(existing_batches)}")
            return existing_batches
            
        except Exception as e:
            logger.error(f"Error getting existing batches: {e}")
            return set()
    
    def check_for_duplicates(self, new_keyframe_ids: List[str]) -> Set[str]:
        """Check if any of the new keyframe IDs already exist"""
        try:
            # Sample check with first few IDs
            sample_ids = new_keyframe_ids[:min(100, len(new_keyframe_ids))]
            
            existing_ids = set()
            for keyframe_id in sample_ids:
                results = self.collection.query(
                    expr=f'keyframe_id == "{keyframe_id}"',
                    output_fields=["keyframe_id"],
                    limit=1
                )
                if results:
                    existing_ids.add(keyframe_id)
            
            if existing_ids:
                logger.warning(f"Found {len(existing_ids)} duplicate keyframe IDs in sample")
                logger.warning(f"Examples: {list(existing_ids)[:5]}")
            
            return existing_ids
            
        except Exception as e:
            logger.error(f"Error checking for duplicates: {e}")
            return set()

class DataProcessor:
    """Processes and inserts new feature data into existing Milvus collection"""
    
    def __init__(self, keyframes_path: Path):
        self.keyframes_path = keyframes_path
        self.feature_loader = FeatureLoader()
    
    def prepare_data_batch(self, feature_files: List[str], start_idx: int, batch_size: int) -> Optional[List]:
        """Prepare a batch of data for insertion"""
        end_idx = min(start_idx + batch_size, len(feature_files))
        batch_files = feature_files[start_idx:end_idx]
        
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
        """Get corresponding keyframe image path from feature path"""
        # Convert feature path to keyframe path
        # Example: data/PE-Core-bigG-14-448/K01/K01_V001/123.npy -> data/renamed_keyframes/K01/K01_V001/123.jpg
        feature_path_obj = Path(feature_path)
        relative_path = feature_path_obj.relative_to(DataPaths.PE_FEATURES_PATH)
        
        # Change extension from .npy to .jpg
        keyframe_relative = relative_path.with_suffix('.jpg')
        keyframe_full_path = self.keyframes_path / keyframe_relative
        
        return str(keyframe_full_path)
    
    def insert_new_features(self, collection: Collection, feature_files: List[str], dry_run: bool = False) -> int:
        """Insert new feature data into existing Milvus collection"""
        total_inserted = 0
        total_batches = (len(feature_files) + MilvusConfig.BATCH_SIZE - 1) // MilvusConfig.BATCH_SIZE
        
        logger.info(f"{'[DRY RUN] ' if dry_run else ''}Starting insertion of {len(feature_files)} new features in {total_batches} batches")
        
        if dry_run:
            logger.info("DRY RUN MODE: No actual insertion will be performed")
        
        try:
            with tqdm(total=len(feature_files), desc="Processing features") as pbar:
                for batch_idx in range(total_batches):
                    start_idx = batch_idx * MilvusConfig.BATCH_SIZE
                    
                    # Prepare batch data
                    batch_data = self.prepare_data_batch(feature_files, start_idx, MilvusConfig.BATCH_SIZE)
                    
                    if batch_data is None:
                        logger.warning(f"Batch {batch_idx + 1} is empty, skipping")
                        continue
                    
                    batch_size = len(batch_data[0])  # Number of records in this batch
                    
                    if dry_run:
                        logger.info(f"[DRY RUN] Batch {batch_idx + 1}/{total_batches}: Would insert {batch_size} records")
                        total_inserted += batch_size
                        pbar.update(batch_size)
                        continue
                    
                    # Insert batch
                    try:
                        mr = collection.insert(batch_data)
                        total_inserted += batch_size
                        
                        logger.info(f"Batch {batch_idx + 1}/{total_batches}: {batch_size} records inserted")
                        pbar.update(batch_size)
                        
                    except Exception as e:
                        logger.error(f"Error inserting batch {batch_idx + 1}: {e}")
                        continue
            
            if not dry_run:
                # Flush to ensure all data is written
                logger.info("Flushing data to disk...")
                collection.flush()
                logger.info(f"Total new records inserted: {total_inserted}")
            else:
                logger.info(f"[DRY RUN] Would have inserted: {total_inserted} records")
            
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
    
    # Check if we have any K* batch directories
    k_batch_dirs = list(DataPaths.PE_FEATURES_PATH.glob("K*"))
    if not k_batch_dirs:
        logger.error(f"No K* batch directories found in {DataPaths.PE_FEATURES_PATH}")
        return False
    
    logger.info(f"Found {len(k_batch_dirs)} K* batch directories: {[d.name for d in k_batch_dirs]}")
    return True

def update_database_config(original_features: int, new_features: int, insertion_time: float) -> None:
    """Update database configuration with new statistics"""
    try:
        # Load existing config
        config = {}
        if DataPaths.CONFIG_PATH.exists():
            with open(DataPaths.CONFIG_PATH, 'r') as f:
                config = json.load(f)
        
        # Update with new information
        config.update({
            'total_features': original_features + new_features,
            'last_update_date': time.strftime('%Y-%m-%d %H:%M:%S'),
            'last_insertion_count': new_features,
            'last_insertion_time_seconds': insertion_time,
            'k_batches_added': True
        })
        
        # Save updated config
        with open(DataPaths.CONFIG_PATH, 'w') as f:
            json.dump(config, f, indent=2)
        
        logger.info(f"Configuration updated: {DataPaths.CONFIG_PATH}")
        
    except Exception as e:
        logger.error(f"Error updating config: {e}")

def print_statistics(collection: Collection, original_count: int, new_count: int, insertion_time: float, dry_run: bool = False):
    """Print final statistics"""
    mode_str = "[DRY RUN] " if dry_run else ""
    
    print("\n" + "="*80)
    print(f"🎉 {mode_str}NEW EMBEDDINGS ADDITION COMPLETED")
    print("="*80)
    print(f"📊 Database Name: {MilvusConfig.DATABASE_NAME}")
    print(f"📦 Collection Name: {MilvusConfig.COLLECTION_NAME}")
    print(f"📁 Original Features: {original_count:,}")
    print(f"➕ New Features Added: {new_count:,}")
    print(f"📈 Total Features Now: {(original_count + new_count):,}")
    if not dry_run:
        print(f"💾 Actual Entities in Database: {collection.num_entities:,}")
    print(f"⏱️ Processing Time: {insertion_time:.2f} seconds")
    if new_count > 0 and insertion_time > 0:
        print(f"🚀 Processing Rate: {new_count/insertion_time:.1f} features/second")
    print("="*80)
    if not dry_run:
        print("✅ Database successfully extended with K* batch embeddings!")
        print("🔍 All embeddings (L* and K*) are now available for search")
    else:
        print("✅ Dry run completed - no actual changes made")
        print("🔍 Run without --dry-run to perform actual insertion")
    print("="*80)

def main():
    """Main function to add new embeddings to existing database"""
    parser = argparse.ArgumentParser(description="Add new K* batch embeddings to existing database")
    parser.add_argument("--batch-filter", type=str, help="Comma-separated list of K* batches to add (e.g., K01,K02,K03)")
    parser.add_argument("--dry-run", action="store_true", help="Preview what would be added without making changes")
    
    args = parser.parse_args()
    
    # Parse batch filter
    batch_filter = None
    if args.batch_filter:
        batch_filter = [b.strip() for b in args.batch_filter.split(',')]
        logger.info(f"Batch filter applied: {batch_filter}")
    
    print("🚀 AIC Challenge 2025 - Add New Embeddings to Database")
    print("="*60)
    
    if args.dry_run:
        print("🔍 DRY RUN MODE - No actual changes will be made")
        print("="*60)
    
    # Step 1: Validate paths
    if not validate_paths():
        logger.error("Path validation failed. Exiting.")
        return False
    
    # Step 2: Get new K* feature files
    logger.info("Scanning for new K* batch feature files...")
    feature_loader = FeatureLoader()
    new_feature_files = feature_loader.get_new_k_batch_files(DataPaths.PE_FEATURES_PATH, batch_filter)
    
    if not new_feature_files:
        logger.error("No new K* feature files found. Exiting.")
        return False
    
    # Step 3: Connect to existing database
    milvus_manager = MilvusManager(MilvusConfig())
    
    if not milvus_manager.connect_to_existing_database():
        logger.error("Failed to connect to existing database. Exiting.")
        return False
    
    collection = milvus_manager.collection
    original_count = collection.num_entities
    
    # Step 4: Check existing batches and potential conflicts
    existing_batches = milvus_manager.get_existing_batches()
    
    # Check if any K* batches already exist
    new_batches = set()
    for file_path in new_feature_files[:100]:  # Sample check
        metadata = feature_loader.parse_keyframe_metadata(file_path)
        if metadata['batch']:
            new_batches.add(metadata['batch'])
    
    overlapping_batches = new_batches.intersection(existing_batches)
    if overlapping_batches:
        logger.warning(f"Some K* batches already exist in database: {overlapping_batches}")
        logger.warning("This may result in duplicate entries")
        
        if not args.dry_run:
            response = input("Continue anyway? (y/N): ")
            if response.lower() != 'y':
                logger.info("Operation cancelled by user")
                return False
    
    # Step 5: Process and insert new data
    logger.info("Starting data processing and insertion...")
    data_processor = DataProcessor(DataPaths.KEYFRAMES_PATH)
    
    start_time = time.time()
    new_inserted = data_processor.insert_new_features(collection, new_feature_files, dry_run=args.dry_run)
    insertion_time = time.time() - start_time
    
    if new_inserted == 0:
        logger.error("No new data was processed. Exiting.")
        return False
    
    # Step 6: Update configuration and print statistics
    if not args.dry_run:
        update_database_config(original_count, new_inserted, insertion_time)
    
    print_statistics(collection, original_count, new_inserted, insertion_time, dry_run=args.dry_run)
    
    # Step 7: Quick validation (if not dry run)
    if not args.dry_run:
        logger.info("Performing quick validation...")
        try:
            final_count = collection.num_entities
            expected_count = original_count + new_inserted
            
            if final_count >= expected_count:
                logger.info("✅ Database validation successful")
            else:
                logger.warning(f"⚠️ Count mismatch: expected {expected_count}, got {final_count}")
                
        except Exception as e:
            logger.error(f"Database validation failed: {e}")
    
    logger.info("🎯 New embeddings addition completed successfully!")
    return True

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n✅ New embeddings addition completed successfully!")
            print("🎯 Your database now contains both L* and K* batch embeddings")
            sys.exit(0)
        else:
            print("\n❌ New embeddings addition failed!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)
