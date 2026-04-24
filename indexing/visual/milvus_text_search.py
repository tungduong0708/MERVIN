#!/usr/bin/env python3
"""
Milvus Text Search Module for AIC Challenge 2025

This module provides text search functionality for the Milvus vector database.
It accepts pre-computed feature vectors (from text queries) and performs similarity
search against the PE-Core-bigG-14-448 keyframe embeddings.

Features:
- Vector similarity search using pre-computed text features
- Flexible result filtering by batch, video, or custom criteria
- Multiple search modes (top-k, threshold-based, batch-specific)
- Optimized for VBS challenge scenarios
- Comprehensive result formatting and metadata

Usage:
    from milvus_text_search import MilvusTextSearch
    
    # Initialize search engine
    searcher = MilvusTextSearch()
    
    # Search with pre-computed text feature vector
    results = searcher.search_by_vector(text_feature_vector, top_k=100)

Author: AIC Challenge 2025 Team
Date: August 2025
"""

import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Union
import time

# Milvus imports
try:
    from pymilvus import connections, db, Collection, utility
except ImportError:
    print("❌ Error: pymilvus not installed. Please run: pip install pymilvus")
    exit(1)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SearchResult:
    """Container for search result with metadata"""
    
    def __init__(self, hit_data: Dict):
        self.keyframe_id = hit_data.get('keyframe_id', '')
        self.batch = hit_data.get('batch', '')
        self.video_id = hit_data.get('video_id', '')
        self.keyframe_number = hit_data.get('keyframe_number', 0)
        self.keyframe_path = hit_data.get('keyframe_path', '')
        self.feature_path = hit_data.get('feature_path', '')
        self.distance = hit_data.get('distance', 1.0)
        self.similarity = 1.0 - self.distance  # Convert distance to similarity score
    
    def to_dict(self) -> Dict:
        """Convert to dictionary format"""
        return {
            'keyframe_id': self.keyframe_id,
            'batch': self.batch,
            'video_id': self.video_id,
            'keyframe_number': self.keyframe_number,
            'keyframe_path': self.keyframe_path,
            'feature_path': self.feature_path,
            'distance': self.distance,
            'similarity': self.similarity
        }
    
    def __str__(self) -> str:
        return f"SearchResult(id={self.keyframe_id}, similarity={self.similarity:.4f})"
    
    def __repr__(self) -> str:
        return self.__str__()

class MilvusTextSearch:
    """Text search engine for AIC Challenge Milvus database"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the text search engine
        
        Args:
            config_path: Path to milvus_config.json (optional)
        """
        self.config = self._load_config(config_path)
        self.collection = None
        self.connected = False
        
        # Connect to database
        if not self._connect_to_database():
            raise RuntimeError("Failed to connect to Milvus database")
    
    def _load_config(self, config_path: Optional[str] = None) -> Dict:
        """Load Milvus configuration from JSON file"""
        if config_path is None:
            # Default config path
            config_path = Path(__file__).parent / "milvus_config.json"
        
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            logger.info(f"Configuration loaded from: {config_path}")
            return config
        except FileNotFoundError:
            logger.error(f"Config file not found: {config_path}")
            # Return default configuration
            return {
                'milvus_host': 'localhost',
                'milvus_port': '19530',
                'database_name': 'aic_challenge_2025',
                'collection_name': 'pe_features',
                'feature_dim': 1280,
                'metric_type': 'COSINE'
            }
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            raise
    
    def _connect_to_database(self) -> bool:
        """Connect to Milvus database and load collection"""
        try:
            # Connect to Milvus
            connections.connect(
                "default", 
                host=self.config['milvus_host'], 
                port=self.config['milvus_port']
            )
            
            # Check if database exists, create if not
            database_name = self.config['database_name']
            existing_dbs = db.list_database()
            
            if database_name not in existing_dbs:
                logger.warning(f"Database '{database_name}' not found. Creating it...")
                db.create_database(database_name)
                logger.info(f"✅ Created database: {database_name}")
            
            # Switch to the correct database
            db.using_database(database_name)
            
            # Load collection
            if not utility.has_collection(self.config['collection_name']):
                logger.error(f"Collection '{self.config['collection_name']}' not found")
                return False
            
            self.collection = Collection(self.config['collection_name'])
            self.collection.load()
            
            logger.info(f"Connected to collection: {self.config['collection_name']}")
            logger.info(f"Total entities: {self.collection.num_entities:,}")
            
            self.connected = True
            return True
            
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    def validate_query_vector(self, query_vector: np.ndarray) -> bool:
        """Validate that query vector has correct dimensions and type"""
        if not isinstance(query_vector, np.ndarray):
            logger.error("Query vector must be a numpy array")
            return False
        
        if query_vector.shape != (self.config['feature_dim'],):
            logger.error(f"Query vector dimension mismatch: got {query_vector.shape}, expected ({self.config['feature_dim']},)")
            return False
        
        if not np.isfinite(query_vector).all():
            logger.error("Query vector contains invalid values (NaN or Inf)")
            return False
        
        return True
    
    def search_by_vector(
        self, 
        query_vector: np.ndarray, 
        top_k: int = 100,
        batch_filter: Optional[List[str]] = None,
        video_filter: Optional[List[str]] = None,
        similarity_threshold: Optional[float] = None,
        nprobe: Optional[int] = None
    ) -> List[SearchResult]:
        """
        Search for similar keyframes using a pre-computed text feature vector
        
        Args:
            query_vector: Pre-computed text feature vector (1280-dimensional)
            top_k: Number of top results to return (default: 100)
            batch_filter: List of batches to search in (e.g., ['L21', 'L22'])
            video_filter: List of specific videos to search in (e.g., ['L21_V001'])
            similarity_threshold: Minimum similarity score (0.0-1.0)
            nprobe: Number of probes for search (affects speed vs accuracy)
        
        Returns:
            List of SearchResult objects sorted by similarity (highest first)
        """
        if not self.connected:
            logger.error("Not connected to database")
            return []
        
        # Validate input vector
        if not self.validate_query_vector(query_vector):
            return []
        
        try:
            # Prepare search parameters
            if nprobe is None:
                nprobe = min(128, max(16, top_k // 8))  # Dynamic nprobe based on top_k
            
            search_params = {
                "metric_type": self.config['metric_type'],
                "params": {"nprobe": nprobe}
            }
            
            # Build filter expression if needed
            filter_expr = self._build_filter_expression(batch_filter, video_filter)
            
            # Perform search
            start_time = time.time()
            
            search_kwargs = {
                "data": [query_vector.astype(np.float32).tolist()],
                "anns_field": "pe_features",
                "param": search_params,
                "limit": top_k,
                "output_fields": [
                    "keyframe_id", "batch", "video_id", 
                    "keyframe_number", "keyframe_path", "feature_path"
                ]
            }
            
            if filter_expr:
                search_kwargs["expr"] = filter_expr
            
            results = self.collection.search(**search_kwargs)
            
            search_time = time.time() - start_time
            
            # Process results
            if not results or len(results[0]) == 0:
                logger.info("No results found for the query")
                return []
            
            # Convert to SearchResult objects
            search_results = []
            for hit in results[0]:
                hit_data = {
                    'keyframe_id': hit.entity.get('keyframe_id'),
                    'batch': hit.entity.get('batch'),
                    'video_id': hit.entity.get('video_id'),
                    'keyframe_number': hit.entity.get('keyframe_number'),
                    'keyframe_path': hit.entity.get('keyframe_path'),
                    'feature_path': hit.entity.get('feature_path'),
                    'distance': hit.distance
                }
                
                result = SearchResult(hit_data)
                
                # Apply similarity threshold if specified
                if similarity_threshold is None or result.similarity >= similarity_threshold:
                    search_results.append(result)
            
            logger.info(f"Search completed in {search_time:.3f}s: {len(search_results)} results")
            return search_results
            
        except Exception as e:
            logger.error(f"Error during search: {e}")
            return []
    
    def _build_filter_expression(
        self, 
        batch_filter: Optional[List[str]], 
        video_filter: Optional[List[str]]
    ) -> Optional[str]:
        """Build filter expression for Milvus search"""
        expressions = []
        
        if batch_filter:
            batch_expr = " or ".join([f'batch == "{batch}"' for batch in batch_filter])
            expressions.append(f"({batch_expr})")
        
        if video_filter:
            video_expr = " or ".join([f'video_id == "{video}"' for video in video_filter])
            expressions.append(f"({video_expr})")
        
        if expressions:
            return " and ".join(expressions)
        
        return None
    
    def search_by_batch(
        self, 
        query_vector: np.ndarray, 
        batch_names: List[str], 
        top_k: int = 50
    ) -> List[SearchResult]:
        """
        Search within specific batches only
        
        Args:
            query_vector: Pre-computed text feature vector
            batch_names: List of batch names (e.g., ['L21', 'L22'])
            top_k: Number of results per batch
        
        Returns:
            List of SearchResult objects
        """
        return self.search_by_vector(
            query_vector=query_vector,
            top_k=top_k,
            batch_filter=batch_names
        )
    
    def search_by_video(
        self, 
        query_vector: np.ndarray, 
        video_ids: List[str], 
        top_k: int = 20
    ) -> List[SearchResult]:
        """
        Search within specific videos only
        
        Args:
            query_vector: Pre-computed text feature vector
            video_ids: List of video IDs (e.g., ['L21_V001', 'L21_V002'])
            top_k: Number of results per video
        
        Returns:
            List of SearchResult objects
        """
        return self.search_by_vector(
            query_vector=query_vector,
            top_k=top_k,
            video_filter=video_ids
        )
    
    def search_with_threshold(
        self, 
        query_vector: np.ndarray, 
        similarity_threshold: float = 0.7,
        max_results: int = 1000
    ) -> List[SearchResult]:
        """
        Search with minimum similarity threshold
        
        Args:
            query_vector: Pre-computed text feature vector
            similarity_threshold: Minimum similarity score (0.0-1.0)
            max_results: Maximum number of results to return
        
        Returns:
            List of SearchResult objects above threshold
        """
        return self.search_by_vector(
            query_vector=query_vector,
            top_k=max_results,
            similarity_threshold=similarity_threshold
        )
    
    def get_video_keyframes(self, video_id: str) -> List[Dict]:
        """
        Get all keyframes for a specific video
        
        Args:
            video_id: Video identifier (e.g., 'L21_V001')
        
        Returns:
            List of keyframe metadata dictionaries
        """
        try:
            expr = f'video_id == "{video_id}"'
            results = self.collection.query(
                expr=expr,
                output_fields=[
                    "keyframe_id", "batch", "video_id", 
                    "keyframe_number", "keyframe_path", "feature_path"
                ]
            )
            
            logger.info(f"Found {len(results)} keyframes for video {video_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error querying video {video_id}: {e}")
            return []
    
    def get_batch_statistics(self) -> Dict[str, int]:
        """Get statistics about keyframes per batch"""
        try:
            # Get all unique batches
            results = self.collection.query(
                expr="",  # No filter - get all
                output_fields=["batch"],
                limit=100000  # Large limit to get all
            )
            
            # Count keyframes per batch
            batch_counts = {}
            for result in results:
                batch = result.get('batch', 'unknown')
                batch_counts[batch] = batch_counts.get(batch, 0) + 1
            
            return batch_counts
            
        except Exception as e:
            logger.error(f"Error getting batch statistics: {e}")
            return {}
    
    def get_database_info(self) -> Dict:
        """Get comprehensive database information"""
        try:
            info = {
                'total_entities': self.collection.num_entities,
                'collection_name': self.config['collection_name'],
                'database_name': self.config['database_name'],
                'feature_dimension': self.config['feature_dim'],
                'metric_type': self.config['metric_type'],
                'batch_statistics': self.get_batch_statistics(),
                'schema_fields': [field.name for field in self.collection.schema.fields]
            }
            return info
        except Exception as e:
            logger.error(f"Error getting database info: {e}")
            return {}

class SearchResultFormatter:
    """Formats and displays search results"""
    
    @staticmethod
    def print_results(
        results: List[SearchResult], 
        query_description: str = "",
        show_count: int = 10,
        show_paths: bool = False
    ) -> None:
        """
        Print formatted search results
        
        Args:
            results: List of SearchResult objects
            query_description: Description of the query (for display)
            show_count: Number of results to display
            show_paths: Whether to show file paths
        """
        if not results:
            print(f"❌ No results found{' for: ' + query_description if query_description else ''}")
            return
        
        actual_show = min(show_count, len(results))
        
        print(f"\n🔍 Search Results{' for: ' + query_description if query_description else ''}")
        print(f"📊 Showing top {actual_show} of {len(results)} total results")
        print("-" * 90)
        print(f"{'Rank':>4} | {'Video ID':>12} | {'Frame':>8} | {'Batch':>6} | {'Similarity':>10}")
        print("-" * 90)
        
        for i, result in enumerate(results[:actual_show]):
            print(f"{i+1:4d} | {result.video_id:>12} | "
                  f"{result.keyframe_number:8d} | "
                  f"{result.batch:>6} | "
                  f"{result.similarity:.6f}")
            
            if show_paths:
                print(f"     Keyframe: {result.keyframe_path}")
                print(f"     Feature:  {result.feature_path}")
        
        print("-" * 90)
    
    @staticmethod
    def group_by_video(results: List[SearchResult]) -> Dict[str, List[SearchResult]]:
        """Group search results by video ID"""
        grouped = {}
        for result in results:
            video_id = result.video_id
            if video_id not in grouped:
                grouped[video_id] = []
            grouped[video_id].append(result)
        
        return grouped
    
    @staticmethod
    def group_by_batch(results: List[SearchResult]) -> Dict[str, List[SearchResult]]:
        """Group search results by batch"""
        grouped = {}
        for result in results:
            batch = result.batch
            if batch not in grouped:
                grouped[batch] = []
            grouped[batch].append(result)
        
        return grouped
    
    @staticmethod
    def get_top_videos(results: List[SearchResult], top_n: int = 10) -> List[Tuple[str, int, float]]:
        """
        Get top videos by number of matches and average similarity
        
        Args:
            results: List of SearchResult objects
            top_n: Number of top videos to return
        
        Returns:
            List of tuples: (video_id, match_count, avg_similarity)
        """
        video_stats = {}
        
        for result in results:
            video_id = result.video_id
            if video_id not in video_stats:
                video_stats[video_id] = {'similarities': [], 'count': 0}
            
            video_stats[video_id]['similarities'].append(result.similarity)
            video_stats[video_id]['count'] += 1
        
        # Calculate average similarities and sort
        video_rankings = []
        for video_id, stats in video_stats.items():
            avg_similarity = np.mean(stats['similarities'])
            video_rankings.append((video_id, stats['count'], avg_similarity))
        
        # Sort by average similarity (descending)
        video_rankings.sort(key=lambda x: x[2], reverse=True)
        
        return video_rankings[:top_n]

class VBSSearchEngine:
    """High-level search engine optimized for VBS challenges"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.searcher = MilvusTextSearch(config_path)
        self.formatter = SearchResultFormatter()
    
    def textual_kis_search(
        self,
        text_feature_vector: np.ndarray,
        mode: str = "standard",
        **kwargs
    ) -> Dict:
        """
        Main textual KIS (Known-Item Search) function
        
        Args:
            text_feature_vector: Pre-computed feature vector from text query
            mode: Search mode - "standard", "batch", "video", "threshold"
            **kwargs: Additional parameters based on mode
        
        Returns:
            Dictionary containing results and metadata
        """
        start_time = time.time()
        
        # Validate input
        if not self.searcher.validate_query_vector(text_feature_vector):
            return {'error': 'Invalid query vector', 'results': []}
        
        # Perform search based on mode
        if mode == "standard":
            top_k = kwargs.get('top_k', 100)
            results = self.searcher.search_by_vector(text_feature_vector, top_k=top_k)
        
        elif mode == "batch":
            batch_names = kwargs.get('batch_names', ['L21', 'L22', 'L23'])
            top_k = kwargs.get('top_k', 50)
            results = self.searcher.search_by_batch(text_feature_vector, batch_names, top_k)
        
        elif mode == "video":
            video_ids = kwargs.get('video_ids', [])
            top_k = kwargs.get('top_k', 20)
            results = self.searcher.search_by_video(text_feature_vector, video_ids, top_k)
        
        elif mode == "threshold":
            threshold = kwargs.get('similarity_threshold', 0.7)
            max_results = kwargs.get('max_results', 1000)
            results = self.searcher.search_with_threshold(text_feature_vector, threshold, max_results)
        
        else:
            logger.error(f"Unknown search mode: {mode}")
            return {'error': f'Unknown search mode: {mode}', 'results': []}
        
        search_time = time.time() - start_time
        
        # Prepare response
        response = {
            'results': [result.to_dict() for result in results],
            'total_results': len(results),
            'search_time': search_time,
            'mode': mode,
            'parameters': kwargs
        }
        
        # Add analysis
        if results:
            response['top_videos'] = self.formatter.get_top_videos(results, top_n=5)
            response['batch_distribution'] = self._get_batch_distribution(results)
        
        return response
    
    def _get_batch_distribution(self, results: List[SearchResult]) -> Dict[str, int]:
        """Get distribution of results across batches"""
        distribution = {}
        for result in results:
            batch = result.batch
            distribution[batch] = distribution.get(batch, 0) + 1
        return distribution
    
    def quick_search_and_display(
        self,
        text_feature_vector: np.ndarray,
        query_description: str = "",
        top_k: int = 100,
        display_count: int = 10
    ) -> List[SearchResult]:
        """
        Convenience method for quick search with formatted display
        
        Args:
            text_feature_vector: Pre-computed feature vector from text
            query_description: Description of the query for display
            top_k: Number of results to retrieve
            display_count: Number of results to display
        
        Returns:
            List of SearchResult objects
        """
        results = self.searcher.search_by_vector(text_feature_vector, top_k=top_k)
        self.formatter.print_results(results, query_description, display_count)
        
        if results:
            # Print summary statistics
            top_videos = self.formatter.get_top_videos(results, top_n=3)
            print(f"\n📈 Top Videos by Relevance:")
            for video_id, count, avg_sim in top_videos:
                print(f"   {video_id}: {count} matches, avg similarity: {avg_sim:.4f}")
        
        return results

# Convenience functions for direct usage
def load_search_engine(config_path: Optional[str] = None) -> VBSSearchEngine:
    """Load and return a configured VBS search engine"""
    return VBSSearchEngine(config_path)

def search_text_vector(
    text_feature_vector: np.ndarray,
    top_k: int = 100,
    config_path: Optional[str] = None
) -> List[Dict]:
    """
    Simple function to search with a text feature vector
    
    Args:
        text_feature_vector: Pre-computed 1280-dimensional feature vector
        top_k: Number of top results to return
        config_path: Path to milvus config file (optional)
    
    Returns:
        List of result dictionaries
    """
    try:
        engine = VBSSearchEngine(config_path)
        response = engine.textual_kis_search(text_feature_vector, top_k=top_k)
        return response.get('results', [])
    except Exception as e:
        logger.error(f"Error in search_text_vector: {e}")
        return []

# Example usage and testing
if __name__ == "__main__":
    """Example usage of the text search module"""
    
    print("🔍 Milvus Text Search Module - AIC Challenge 2025")
    print("="*60)
    
    try:
        # Initialize search engine
        print("🚀 Initializing search engine...")
        vbs_engine = VBSSearchEngine()
        
        # Get database info
        db_info = vbs_engine.searcher.get_database_info()
        print(f"📊 Database loaded: {db_info['total_entities']:,} keyframes")
        print(f"📏 Feature dimension: {db_info['feature_dimension']}")
        
        # Print batch statistics
        print(f"\n📦 Batch distribution:")
        for batch, count in sorted(db_info['batch_statistics'].items()):
            print(f"   {batch}: {count:,} keyframes")
        
        # Example: Create a random test vector (in practice, this would come from text encoding)
        print(f"\n🧪 Testing with random feature vector...")
        test_vector = np.random.rand(1280).astype(np.float32)
        
        # Perform test search
        results = vbs_engine.quick_search_and_display(
            text_feature_vector=test_vector,
            query_description="Random test vector",
            top_k=50,
            display_count=5
        )
        
        print(f"\n✅ Search module is ready for VBS challenges!")
        print(f"🎯 Use textual_kis_search() with your text feature vectors")
        
    except Exception as e:
        logger.error(f"Error in example usage: {e}")
        print(f"❌ Failed to initialize search engine: {e}")
        print("💡 Make sure the database is initialized and Milvus is running")
