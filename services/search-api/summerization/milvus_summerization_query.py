#!/usr/bin/env python3
"""
Milvus Summarization Query Module

This module provides search functionality for the summarization embeddings
stored in Milvus database.

Usage:
    from summerization.milvus_summerization_query import search_summerizations_simple

Author: AIC Challenge 2025 Team
Date: November 2025
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional

from pymilvus import connections, Collection
from sentence_transformers import SentenceTransformer
from pyvi.ViTokenizer import tokenize

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global variables for model and collection
_model = None
_collection = None
_config = None


def load_config() -> Dict:
    """Load Milvus configuration from JSON file"""
    global _config
    if _config is not None:
        return _config

    config_path = Path(__file__).parent / "milvus_config.json"
    
    if not config_path.exists():
        logger.warning(f"Config file not found: {config_path}")
        # Return default config
        _config = {
            "milvus_host": "localhost",
            "milvus_port": "19530",
            "database_name": "aic_challenge_2025",
            "collection_name": "summerization_embeddings",
            "metric_type": "COSINE",
        }
        return _config

    try:
        with open(config_path, "r") as f:
            _config = json.load(f)
        logger.info(f"Loaded config from: {config_path}")
        return _config
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        raise


def initialize_model() -> SentenceTransformer:
    """Initialize the Vietnamese embedding model"""
    global _model
    if _model is not None:
        return _model

    logger.info("Loading Vietnamese embedding model...")
    try:
        _model = SentenceTransformer("dangvantuan/vietnamese-embedding")
        logger.info("✓ Model loaded successfully")
        return _model
    except Exception as e:
        logger.error(f"Error loading model: {e}")
        raise


def initialize_collection() -> Collection:
    """Initialize connection to Milvus collection"""
    global _collection
    if _collection is not None:
        return _collection

    config = load_config()

    try:
        # Connect to Milvus
        connections.connect(
            alias="default",
            host=config.get("milvus_host", "localhost"),
            port=config.get("milvus_port", "19530"),
        )
        logger.info(f"Connected to Milvus at {config.get('milvus_host')}:{config.get('milvus_port')}")

        # Get collection
        from pymilvus import db
        db.using_database(config.get("database_name", "aic_challenge_2025"))
        
        _collection = Collection(config.get("collection_name", "summerization_embeddings"))
        _collection.load()
        
        logger.info(f"✓ Collection loaded: {_collection.name}")
        logger.info(f"  Total entities: {_collection.num_entities}")
        
        return _collection

    except Exception as e:
        logger.error(f"Error initializing collection: {e}")
        raise


def encode_query(text: str) -> List[float]:
    """
    Encode query text into embedding vector
    
    Args:
        text: Query text in Vietnamese
        
    Returns:
        Embedding vector as list of floats
    """
    model = initialize_model()
    
    try:
        # Tokenize Vietnamese text
        tokenized_text = tokenize(text)
        
        # Encode to embedding
        embedding = model.encode([tokenized_text], convert_to_numpy=True, normalize_embeddings=True)
        
        return embedding[0].tolist()
        
    except Exception as e:
        logger.error(f"Error encoding query: {e}")
        raise


def search_summerizations_simple(
    query_text: str = "",
    filter_text: str = "",
    top_k: int = 10
) -> List[Dict]:
    """
    Search summarization embeddings using text query and optional filter
    
    Args:
        query_text: Semantic search query (optional)
        filter_text: Text filter to match in content (optional)
        top_k: Number of results to return
        
    Returns:
        List of search results with video_id, text, sentence_id, and score
    """
    collection = initialize_collection()
    config = load_config()
    
    results = []
    
    try:
        # Case 1: Only filter_text (no semantic search)
        if filter_text and not query_text:
            logger.info(f"Performing text filter search: '{filter_text}'")
            
            # Query using expression matching
            expr = f'text like "%{filter_text.lower()}%"'
            
            query_results = collection.query(
                expr=expr,
                output_fields=["video_id", "sentence_id", "text"],
                limit=top_k
            )
            
            for result in query_results:
                results.append({
                    "video_id": result.get("video_id"),
                    "sentence_id": result.get("sentence_id"),
                    "text": result.get("text"),
                    "score": 1.0  # Perfect match for filter
                })
        
        # Case 2: Semantic search with optional filter
        else:
            logger.info(f"Performing semantic search: '{query_text}'")
            
            # Encode query
            query_embedding = encode_query(query_text)
            
            # Search parameters
            search_params = {
                "metric_type": config.get("metric_type", "COSINE"),
                "params": {"nprobe": 10}
            }
            
            # Build expression for filter if provided
            expr = None
            if filter_text:
                expr = f'text like "%{filter_text.lower()}%"'
                logger.info(f"Applying filter: '{filter_text}'")
            
            # Perform search
            search_results = collection.search(
                data=[query_embedding],
                anns_field="embedding",
                param=search_params,
                limit=top_k * 2 if filter_text else top_k,  # Get more results if filtering
                expr=expr,
                output_fields=["video_id", "sentence_id", "text"]
            )
            
            # Format results
            for hit in search_results[0][:top_k]:
                results.append({
                    "video_id": hit.entity.get("video_id"),
                    "sentence_id": hit.entity.get("sentence_id"),
                    "text": hit.entity.get("text"),
                    "score": float(hit.score)
                })
        
        logger.info(f"Found {len(results)} results")
        return results
        
    except Exception as e:
        logger.error(f"Error during search: {e}")
        raise


def search_by_video_id(video_id: str, top_k: int = 10) -> List[Dict]:
    """
    Get all summarization segments for a specific video
    
    Args:
        video_id: Video ID to search for
        top_k: Maximum number of results to return
        
    Returns:
        List of summarization segments for the video
    """
    collection = initialize_collection()
    
    try:
        expr = f'video_id == "{video_id}"'
        
        results = collection.query(
            expr=expr,
            output_fields=["video_id", "sentence_id", "text"],
            limit=top_k
        )
        
        return [
            {
                "video_id": r.get("video_id"),
                "sentence_id": r.get("sentence_id"),
                "text": r.get("text"),
            }
            for r in results
        ]
        
    except Exception as e:
        logger.error(f"Error searching by video_id: {e}")
        raise


# Test function
if __name__ == "__main__":
    print("Testing Milvus Summarization Query...")
    
    # Test search
    try:
        results = search_summerizations_simple(
            query_text="thời tiết hôm nay",
            top_k=5
        )
        
        print(f"\n✓ Found {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"\n{i}. Video: {result['video_id']}")
            print(f"   Sentence ID: {result['sentence_id']}")
            print(f"   Score: {result['score']:.4f}")
            print(f"   Text: {result['text'][:100]}...")
            
    except Exception as e:
        print(f"✗ Error: {e}")
