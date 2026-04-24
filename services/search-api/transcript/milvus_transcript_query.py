#!/usr/bin/env python3
"""
Milvus Transcript Query Service for AIC Challenge 2025

This script provides transcript search functionality using Milvus vector database.
It replaces the FAISS-based transcript_query.py with Milvus backend.

Features:
- Semantic search using Vietnamese embeddings
- Fast vector similarity search with Milvus
- Frame ID mapping for video segments
- Optimized for real-time search

Usage:
    python milvus_transcript_query.py

Author: AIC Challenge 2025 Team
Date: September 2025
"""

import sys
import json
import pandas as pd
import logging
from pathlib import Path
from typing import List, Dict, Tuple
from sentence_transformers import SentenceTransformer

# Milvus imports
try:
    from pymilvus import connections, db, Collection
except ImportError:
    print("❌ Error: pymilvus not installed. Please run: pip install pymilvus")
    sys.exit(1)


# Configuration
class MilvusTranscriptQueryConfig:
    """Configuration for Milvus transcript query"""

    MILVUS_HOST = "localhost"
    MILVUS_PORT = "19530"
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "transcript_embeddings"
    MODEL_NAME = "dangvantuan/vietnamese-embedding"
    METRIC_TYPE = "COSINE"
    SEARCH_PARAMS = {"metric_type": "COSINE", "params": {"nprobe": 10}}


class TranscriptQueryPaths:
    """Data paths for transcript query"""

    BASE_DIR = Path(__file__).parent
    KEYFRAMES_MAP_DIR = BASE_DIR / "data" / "timestamp_mappings"
    CONFIG_FILE = BASE_DIR.parent / "transcript_milvus_config.json"


# Setup logging
def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )
    return logging.getLogger(__name__)


logger = setup_logging()


class MilvusTranscriptSearcher:
    """Handles transcript search using Milvus database"""

    def __init__(self):
        self.model = None
        self.collection = None
        self.keyframes_cache = {}

    def initialize(self) -> bool:
        """Initialize the searcher with model and database connection"""
        try:
            # Load sentence transformer model
            logger.info(f"Loading model: {MilvusTranscriptQueryConfig.MODEL_NAME}")
            self.model = SentenceTransformer(MilvusTranscriptQueryConfig.MODEL_NAME)
            logger.info("Model loaded successfully")

            # Connect to Milvus
            logger.info("Connecting to Milvus...")
            connections.connect(
                "default",
                host=MilvusTranscriptQueryConfig.MILVUS_HOST,
                port=MilvusTranscriptQueryConfig.MILVUS_PORT,
            )

            # Use the correct database
            db.using_database(MilvusTranscriptQueryConfig.DATABASE_NAME)

            # Get collection
            self.collection = Collection(MilvusTranscriptQueryConfig.COLLECTION_NAME)
            self.collection.load()

            logger.info(
                f"Connected to collection: {MilvusTranscriptQueryConfig.COLLECTION_NAME}"
            )
            logger.info(f"Collection entities: {self.collection.num_entities}")

            return True

        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            return False

    def search(
        self, query_text: str = "", filter_text: str = "", top_k: int = 100
    ) -> List[Dict]:
        """Search for similar transcript segments with optional filtering"""
        try:
            results = []
            
            # Convert filter text to lowercase for consistent matching
            filter_text = filter_text.lower() if filter_text else ""

            # Case 1: Only filter text, no query text - return all matching filter results
            if filter_text and not query_text.strip():
                # Use Milvus expression to filter by text content
                filter_expr = f'text like "%{filter_text}%"'

                # Query all entities with filter
                query_results = self.collection.query(
                    expr=filter_expr,
                    output_fields=["video_id", "text", "start", "end"],
                    limit=top_k,
                )

                # Process query results
                for entity in query_results:
                    result = {
                        "video_id": entity.get("video_id"),
                        "text": entity.get("text"),
                        "start": entity.get("start"),
                        "end": entity.get("end"),
                        "score": 1.0,  # Perfect match for filter-only queries
                    }

                    # Get frame IDs for this segment
                    frame_ids = self.get_frames_for_segment(
                        result["video_id"], result["start"], result["end"]
                    )
                    result["frame_ids"] = frame_ids
                    results.append(result)

            # Case 2: Query text with optional filter
            elif query_text.strip():
                # Generate query embedding
                query_embedding = self.model.encode([query_text])[0].tolist()

                # Prepare search parameters with optional filter
                search_params = MilvusTranscriptQueryConfig.SEARCH_PARAMS.copy()
                if filter_text:
                    # Add filter expression for text content
                    filter_expr = f'text like "%{filter_text}%"'
                    search_params["expr"] = filter_expr

                # Perform search in Milvus
                search_results = self.collection.search(
                    data=[query_embedding],
                    anns_field="embedding",
                    param=search_params,
                    expr=filter_expr if filter_text else None,
                    limit=top_k,
                    output_fields=["video_id", "text", "start", "end"],
                )

                # Process search results
                for hit in search_results[0]:
                    result = {
                        "video_id": hit.entity.get("video_id"),
                        "text": hit.entity.get("text"),
                        "start": hit.entity.get("start"),
                        "end": hit.entity.get("end"),
                        "score": hit.score,
                    }

                    # Get frame IDs for this segment
                    frame_ids = self.get_frames_for_segment(
                        result["video_id"], result["start"], result["end"]
                    )
                    result["frame_ids"] = frame_ids
                    results.append(result)

            # Case 3: No query and no filter - return error
            else:
                logger.warning("No query text or filter text provided")
                return []

            logger.info(
                f"Found {len(results)} results for query: '{query_text[:50]}...' filter: '{filter_text[:50]}...'"
            )
            return results

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def get_frames_for_segment(
        self, video_id: str, start_time: float, end_time: float
    ) -> List[int]:
        """Get frame IDs for a video segment based on timestamp"""
        try:
            # Load keyframe mapping if not cached
            if video_id not in self.keyframes_cache:
                csv_path = TranscriptQueryPaths.KEYFRAMES_MAP_DIR / f"{video_id}.csv"

                if not csv_path.exists():
                    logger.warning(f"Keyframe mapping not found: {csv_path}")
                    return []

                df = pd.read_csv(csv_path)
                self.keyframes_cache[video_id] = df

            df = self.keyframes_cache[video_id]

            # Find frames within the time range
            mask = (df["timestamp"] >= start_time) & (df["timestamp"] <= end_time)
            frame_indices = df[mask]["frame_id"].tolist()

            return frame_indices

        except Exception as e:
            logger.error(
                f"Error getting frames for {video_id} ({start_time}-{end_time}): {e}"
            )
            return []


class TranscriptQueryAPI:
    """API wrapper for transcript search functionality"""

    def __init__(self):
        self.searcher = MilvusTranscriptSearcher()
        self.initialized = False

    def initialize(self) -> bool:
        """Initialize the API"""
        if self.searcher.initialize():
            self.initialized = True
            logger.info("Transcript Query API initialized successfully")
            return True
        else:
            logger.error("Failed to initialize Transcript Query API")
            return False

    def search_transcripts(
        self, query_text: str = "", filter_text: str = "", top_k: int = 100
    ) -> Dict:
        """Search transcripts and return formatted results"""
        if not self.initialized:
            return {"error": "API not initialized", "results": []}

        try:
            # Perform search with optional filter
            results = self.searcher.search(query_text, filter_text, top_k)

            # Format results for API response
            formatted_results = []
            for result in results:
                formatted_result = {
                    "video_id": result["video_id"],
                    "text": result["text"],
                    "frame_ids": result["frame_ids"],
                    "start_time": result["start"],
                    "end_time": result["end"],
                    "score": result["score"],
                }
                formatted_results.append(formatted_result)

            return {
                "query": query_text,
                "filter": filter_text,
                "total_results": len(formatted_results),
                "results": formatted_results,
            }

        except Exception as e:
            logger.error(f"Search API error: {e}")
            return {"error": str(e), "results": []}


def search_transcripts_simple(
    query_text: str = "", filter_text: str = "", top_k: int = 100
) -> Dict:
    """
    Simple transcript search function for easy import by other services.
    Handles all initialization and returns formatted results.

    Args:
        query_text: Text query to search for (optional)
        filter_text: Filter text to match in transcript content (optional)
        top_k: Number of results to return

    Returns:
        Dict with query, filter, total_results, and results list
    """
    try:
        print("🚀 Performing simple transcript search...")
        # Initialize API
        api = TranscriptQueryAPI()

        if not api.initialize():
            return {"error": "Failed to initialize transcript search", "results": []}

        # Perform search with filter
        results = api.search_transcripts(query_text, filter_text, top_k)

        return results

    except Exception as e:
        logger.error(f"Simple search error: {e}")
        return {"error": str(e), "results": []}


def search_faiss_milvus(
    query_text: str, top_k: int = 100
) -> Tuple[List[Dict], List[int]]:
    """
    Legacy function signature for backward compatibility with existing code.
    Now uses Milvus backend instead of FAISS.
    """
    api = TranscriptQueryAPI()

    if not api.initialize():
        return [], []

    results = api.search_transcripts(
        query_text, "", top_k
    )  # Empty filter for legacy compatibility

    if "error" in results:
        logger.error(f"Search error: {results['error']}")
        return [], []

    # Extract candidates and frame IDs for backward compatibility
    candidates = []
    all_frame_ids = []

    for result in results["results"]:
        candidate = {
            "video_id": result["video_id"],
            "text": result["text"],
            "start": result["start_time"],
            "end": result["end_time"],
            "score": result["score"],
        }
        candidates.append(candidate)
        all_frame_ids.extend(result["frame_ids"])

    return candidates, all_frame_ids


def load_config() -> Dict:
    """Load configuration from saved config file"""
    try:
        if TranscriptQueryPaths.CONFIG_FILE.exists():
            with open(TranscriptQueryPaths.CONFIG_FILE, "r") as f:
                return json.load(f)
        else:
            logger.warning(f"Config file not found: {TranscriptQueryPaths.CONFIG_FILE}")
            return {}
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        return {}


def main():
    """Main function for testing the transcript search"""
    print("🚀 AIC Challenge 2025 - Milvus Transcript Search")
    print("=" * 50)

    # Initialize API
    api = TranscriptQueryAPI()

    if not api.initialize():
        print("❌ Failed to initialize transcript search")
        return

    print("✅ Transcript search initialized successfully")
    print("\n💡 Usage:")
    print("  - Enter a search query for semantic search")
    print("  - Enter 'filter:keyword' to filter by text content")
    print("  - Enter 'query text filter:keyword' for both search and filter")
    print("  - Enter 'quit' to exit")

    # Test search
    while True:
        try:
            user_input = input("\nEnter search query (or 'quit' to exit): ").strip()

            if user_input.lower() in ["quit", "exit", "q"]:
                break

            if not user_input:
                continue

            # Parse input for filter and query
            filter_text = ""
            query_text = user_input

            if "filter:" in user_input:
                parts = user_input.split("filter:")
                query_text = parts[0].strip()
                filter_text = parts[1].strip() if len(parts) > 1 else ""

            print(f"\n🔍 Query: '{query_text}' | Filter: '{filter_text}'")

            # Perform search
            results = api.search_transcripts(query_text, filter_text, top_k=10)

            if "error" in results:
                print(f"❌ Error: {results['error']}")
                continue

            print(f"📊 Found {results['total_results']} results")

            # Display results
            for i, result in enumerate(results["results"][:5], 1):
                print(f"\n{i}. Video: {result['video_id']}")
                print(f"   Text: {result['text'][:100]}...")
                print(
                    f"   Time: {result['start_time']:.2f}s - {result['end_time']:.2f}s"
                )
                print(f"   Score: {result['score']:.4f}")
                print(f"   Frames: {len(result['frame_ids'])} frames")

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()
