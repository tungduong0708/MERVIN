#!/usr/bin/env python3
"""
Combined Search Service for AIC Text Search (Milvus-based)

Combines both visual KIS search and transcript search functionality
into a single FastAPI service using Milvus for both backends.

Usage:
    python app.py [--port PORT] [--cpu-only]
"""

import sys
import time
import argparse
import os
import numpy as np
from pathlib import Path
from typing import List, Optional
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

# Import transcript search components
try:
    from transcript.milvus_transcript_query import search_transcripts_simple
except ImportError:
    print("❌ Warning: Milvus transcript query not available")
    search_transcripts_simple = None

# Import summarization search components
try:
    from summerization.milvus_summerization_query import search_summerizations_simple
except ImportError:
    print("❌ Warning: Milvus summarization query not available")
    search_summerizations_simple = None

# Global variables for components
search_engine = None
encode_function = None
model = None
tokenizer = None
device = None


# Pydantic models with modern validation
class SearchRequest(BaseModel):
    query: str = Field(
        ..., min_length=1, max_length=500, description="Text query to search"
    )
    top_k: Optional[int] = Field(
        100, ge=1, le=10000, description="Number of results to return"
    )


class TranscriptSearchRequest(BaseModel):
    query_text: str = Field(
        "",
        min_length=0,
        max_length=500,
        description="Text query to search for (optional)",
    )
    filter_text: str = Field(
        "",
        min_length=0,
        max_length=500,
        description="Filter text to match in transcript content (optional)",
    )
    top_k: Optional[int] = Field(
        100, ge=1, le=1000, description="Number of results to return"
    )


class TemporalSearchRequest(BaseModel):
    query1: str = Field(
        ..., min_length=1, max_length=500, description="Text query for first scene (event 1)"
    )
    query2: str = Field(
        ..., min_length=1, max_length=500, description="Text query for second scene (event 2)"
    )
    top_k: Optional[int] = Field(
        100, ge=1, le=1000, description="Number of final results to return"
    )
    max_frame_distance: Optional[int] = Field(
        9000, ge=1, le=50000, description="Maximum frame distance between two scenes (default: 5 minutes at 30fps)"
    )


class RerankRequest(BaseModel):
    video_id: str = Field(
        ..., min_length=1, description="Video ID (e.g., K01_V001)"
    )
    frame_id: str = Field(
        ..., min_length=1, description="Frame ID (e.g., 000123)"
    )
    top_k: Optional[int] = Field(
        100, ge=1, le=10000, description="Number of results to return"
    )


class SearchResultItem(BaseModel):
    video_id: str
    frame_id: str


class TranscriptResultItem(BaseModel):
    video_id: str
    text: str
    frame_ids: List[int]
    start_time: float
    end_time: float
    score: float


class SummerizationResultItem(BaseModel):
    video_id: str
    sentence_id: int
    text: str
    score: float


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResultItem]
    total_results: int
    search_time_ms: float


class TranscriptSearchResponse(BaseModel):
    query: str
    filter: str
    results: List[TranscriptResultItem]
    total_results: int
    search_time_ms: float


class SummerizationSearchResponse(BaseModel):
    query: str
    filter: str
    results: List[SummerizationResultItem]
    total_results: int
    search_time_ms: float


class HealthResponse(BaseModel):
    status: str
    visual_search: bool
    transcript_search: bool
    summerization_search: bool
    message: str


def initialize_text_encoder(force_cpu: bool = False):
    """Initialize the text encoding model for visual search"""
    global model, tokenizer, device, encode_function

    print("🤖 Loading PE-Core text encoding model...")
    try:
        import torch
        import open_clip
        import numpy as np

        model_id = "hf-hub:timm/PE-Core-bigG-14-448"

        # Determine device
        if force_cpu or not torch.cuda.is_available():
            device = "cpu"
            print("   📱 Using CPU device")
        else:
            try:
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                print(f"   📱 GPU memory: {gpu_memory:.1f} GB")
                device = "cuda" if gpu_memory >= 6 else "cpu"
                print(f"   📱 Selected device: {device}")
            except:
                device = "cpu"
                print("   📱 GPU check failed, using CPU")

        # Load model
        print("   ⏳ Loading model components...")
        model, _, preprocess = open_clip.create_model_and_transforms(
            model_id, device=device, cache_dir="./model_cache"
        )
        tokenizer = open_clip.get_tokenizer(model_id)
        model.eval()

        print(f"   ✅ Model loaded on {device}")

        # Create encoding function
        def encode_text(text: str):
            try:
                text_tokens = tokenizer([text], context_length=model.context_length)

                with torch.no_grad():
                    if device == "cuda":
                        text_tokens = text_tokens.cuda()
                        with torch.cuda.amp.autocast():
                            text_features = model.encode_text(
                                text_tokens, normalize=True
                            )
                    else:
                        text_features = model.encode_text(text_tokens, normalize=True)

                text_vector = text_features.cpu().numpy().flatten().astype(np.float32)

                if text_vector.shape[0] != 1280:
                    raise ValueError(
                        f"Expected 1280 dimensions, got {text_vector.shape[0]}"
                    )

                return text_vector

            except Exception as e:
                print(f"❌ Encoding error: {e}")
                return None

        encode_function = encode_text

        # Test encoding
        print("   🧪 Testing text encoding...")
        test_result = encode_function("test query")
        if test_result is not None:
            print("   ✅ Text encoding test passed")
            return True
        else:
            print("   ❌ Text encoding test failed")
            return False

    except Exception as e:
        print(f"   ❌ Model loading failed: {e}")
        if "out of memory" in str(e).lower() and not force_cpu:
            print("   🔄 Retrying with CPU-only mode...")
            return initialize_text_encoder(force_cpu=True)
        return False


def initialize_search_database():
    """Initialize the visual search engine"""
    global search_engine

    print("🗃️ Loading visual search database...")
    try:
        # Add indexing/visual path for Milvus visual search
        indexing_visual_path = Path(__file__).parent.parent.parent / "indexing" / "visual"
        sys.path.insert(0, str(indexing_visual_path))
        from milvus_text_search import VBSSearchEngine

        print("   ⏳ Connecting to Milvus database...")
        # Don't pass config_path - let it use default config from indexing/visual/
        search_engine = VBSSearchEngine()

        # Test connection
        db_info = search_engine.searcher.get_database_info()
        total_entities = db_info.get("total_entities", 0)
        print(f"   ✅ Visual database connected: {total_entities:,} keyframes")

        return True

    except Exception as e:
        print(f"   ❌ Visual search database connection failed: {e}")
        import traceback
        traceback.print_exc()
        return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Modern FastAPI lifespan event handler"""
    # Startup
    print("🚀 Starting Combined AIC Search Service (Milvus-based)...")
    print("⏳ Initializing components (this may take 30 seconds)...")

    # Get CPU-only flag from environment
    force_cpu = os.environ.get("FORCE_CPU", "true").lower() == "true"

    # Initialize visual search components
    visual_success = False
    try:
        model_success = initialize_text_encoder(force_cpu=force_cpu)
        db_success = initialize_search_database()
        visual_success = model_success and db_success
        if visual_success:
            print("   ✅ Visual search initialized successfully")
        else:
            print("   ⚠️  Visual search initialization incomplete")
    except Exception as e:
        print(f"   ❌ Visual search initialization failed: {e}")

    # Initialize transcript search components
    transcript_success = search_transcripts_simple is not None
    if transcript_success:
        print("   ✅ Milvus transcript search ready")
    else:
        print("   ❌ Transcript search not available")
    
    # Initialize summarization search components
    summerization_success = search_summerizations_simple is not None
    if summerization_success:
        print("   ✅ Milvus summarization search ready")
    else:
        print("   ❌ Summarization search not available")

    # Print summary
    if visual_success or transcript_success or summerization_success:
        print("\n🎉 Search services ready!")
        print("   📋 Available endpoints:")
        if visual_success:
            print("   ✅ Visual search ready")
        if transcript_success:
            print("   ✅ Transcript search ready")
        if summerization_success:
            print("   ✅ Summarization search ready")
    else:
        print("\n❌ No search services available!")
        print("   Please check Milvus connection and data indexing")

    yield

    # Shutdown
    print("👋 Shutting down combined service...")


# Initialize FastAPI app with lifespan
app = FastAPI(
    title="Combined AIC Search API (Milvus)",
    description="Combined service for visual KIS search and Milvus-based transcript search",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    visual_ok = encode_function is not None and search_engine is not None
    transcript_ok = search_transcripts_simple is not None
    summerization_ok = search_summerizations_simple is not None

    if visual_ok and transcript_ok and summerization_ok:
        status = "healthy"
        message = "All services operational"
    elif visual_ok or transcript_ok or summerization_ok:
        status = "partial"
        message = "Some services unavailable"
    else:
        status = "unhealthy"
        message = "No services available"

    return HealthResponse(
        status=status,
        visual_search=visual_ok,
        transcript_search=transcript_ok,
        summerization_search=summerization_ok,
        message=message,
    )


@app.get("/info")
async def get_info():
    """Get service information"""
    return {
        "service": "Combined AIC Search API (Milvus)",
        "version": "2.0.0",
        "features": {
            "visual_search": encode_function is not None and search_engine is not None,
            "transcript_search": search_transcripts_simple is not None,
            "summerization_search": search_summerizations_simple is not None,
            "backend": "Milvus",
        },
        "endpoints": [
            "/health",
            "/info",
            "/search/visual",
            "/search/transcript",
            "/search/summerization",
            "/search",
        ],
    }


@app.post("/search/visual", response_model=SearchResponse)
async def search_visual(request: SearchRequest):
    """Visual KIS search endpoint"""
    if encode_function is None or search_engine is None:
        raise HTTPException(
            status_code=503, detail="Visual search service not available"
        )

    start_time = time.time()

    try:
        # Encode query
        print(f"🔍 Visual search: '{request.query[:50]}...'")
        query_embedding = encode_function(request.query)

        # Search database using the correct method
        search_response = search_engine.textual_kis_search(query_embedding, top_k=request.top_k)
        
        # Check if there was an error
        if 'error' in search_response:
            raise HTTPException(status_code=500, detail=f"Search error: {search_response['error']}")
        
        search_results = search_response.get('results', [])

        # Group results by video_id
        video_groups = {}
        for result in search_results:
            # Handle both dict and SearchResult object formats
            if hasattr(result, 'to_dict'):
                result_dict = result.to_dict()
            else:
                result_dict = result
            
            video_id = result_dict.get("video_id", "")
            keyframe_id = result_dict.get("keyframe_id", "")
            frame_id = keyframe_id.split("_")[-1] if "_" in keyframe_id else keyframe_id
            score = result_dict.get("score", 0.0)
            
            if video_id not in video_groups:
                video_groups[video_id] = []
            
            video_groups[video_id].append({
                'frame_id': frame_id,
                'score': score
            })
        
        # Sort videos by highest similarity score (best frame in each video)
        sorted_videos = sorted(
            video_groups.items(), 
            key=lambda x: max(item['score'] for item in x[1]), 
            reverse=True
        )
        
        # Flatten results: all frames from best video, then next video, etc.
        results = []
        for video_id, frames in sorted_videos:
            # Sort frames within each video by score
            frames.sort(key=lambda x: x['score'], reverse=True)
            for frame_data in frames:
                results.append(
                    SearchResultItem(
                        video_id=video_id,
                        frame_id=frame_data['frame_id'],
                    )
                )

        search_time_ms = (time.time() - start_time) * 1000
        
        print(f"   ✅ Found frames in {len(video_groups)} videos, returning {len(results)} results")

        return SearchResponse(
            query=request.query,
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Visual search failed: {str(e)}")


@app.post("/search/rerank", response_model=SearchResponse)
async def rerank_by_frame(request: RerankRequest):
    """Rerank search results based on a specific frame's visual embedding"""
    if search_engine is None:
        raise HTTPException(
            status_code=503, detail="Visual search service not available"
        )

    start_time = time.time()

    try:
        # Construct path to the .npy file
        # Path format: F:\Repositories\AIC-HCMC-2025\data\PE-Core-bigG-14-448\K01\K01_V001\000123.npy
        embeddings_base_path = Path(r"F:\Repositories\AIC-HCMC-2025\data\PE-Core-bigG-14-448")
        
        # Extract batch from video_id (e.g., K01_V001 -> K01)
        batch = request.video_id.split('_')[0]
        
        # Pad frame_id to 6 digits if needed
        frame_id = request.frame_id.zfill(6)
        
        # Construct full path
        embedding_path = embeddings_base_path / batch / request.video_id / f"{frame_id}.npy"
        
        print(f"🔍 Rerank search: video_id='{request.video_id}', frame_id='{frame_id}'")
        print(f"   📁 Loading embedding from: {embedding_path}")
        
        # Check if file exists
        if not embedding_path.exists():
            raise HTTPException(
                status_code=404, 
                detail=f"Embedding file not found: {embedding_path}"
            )
        
        # Load the embedding
        try:
            query_embedding = np.load(str(embedding_path))
            print(f"   ✅ Loaded embedding shape: {query_embedding.shape}")
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to load embedding: {str(e)}"
            )
        
        # Ensure embedding is the right shape (should be 1D array)
        if len(query_embedding.shape) > 1:
            query_embedding = query_embedding.flatten()

        # Search database using the same method as search_visual
        search_response = search_engine.textual_kis_search(query_embedding, top_k=request.top_k)
        
        # Check if there was an error
        if 'error' in search_response:
            raise HTTPException(status_code=500, detail=f"Search error: {search_response['error']}")
        
        search_results = search_response.get('results', [])

        # Group results by video_id (same logic as search_visual)
        video_groups = {}
        for result in search_results:
            # Handle both dict and SearchResult object formats
            if hasattr(result, 'to_dict'):
                result_dict = result.to_dict()
            else:
                result_dict = result
            
            video_id = result_dict.get("video_id", "")
            keyframe_id = result_dict.get("keyframe_id", "")
            frame_id = keyframe_id.split("_")[-1] if "_" in keyframe_id else keyframe_id
            score = result_dict.get("score", 0.0)
            
            if video_id not in video_groups:
                video_groups[video_id] = []
            
            video_groups[video_id].append({
                'frame_id': frame_id,
                'score': score
            })
        
        # Sort videos by highest similarity score (best frame in each video)
        sorted_videos = sorted(
            video_groups.items(), 
            key=lambda x: max(item['score'] for item in x[1]), 
            reverse=True
        )
        
        # Flatten results: all frames from best video, then next video, etc.
        results = []
        for video_id, frames in sorted_videos:
            # Sort frames within each video by score
            frames.sort(key=lambda x: x['score'], reverse=True)
            for frame_data in frames:
                results.append(
                    SearchResultItem(
                        video_id=video_id,
                        frame_id=frame_data['frame_id'],
                    )
                )

        search_time_ms = (time.time() - start_time) * 1000
        
        print(f"   ✅ Rerank complete: Found frames in {len(video_groups)} videos, returning {len(results)} results")

        return SearchResponse(
            query=f"Rerank by {request.video_id}:{request.frame_id}",
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms,
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Rerank failed: {str(e)}")


@app.post("/search/transcript", response_model=TranscriptSearchResponse)
async def search_transcript(request: TranscriptSearchRequest):
    """Milvus-based transcript search endpoint with filtering support"""
    if search_transcripts_simple is None:
        raise HTTPException(
            status_code=503, detail="Transcript search service not available"
        )

    # Convert filter text to lowercase for consistent matching with database
    filter_text = request.filter_text.lower() if request.filter_text else ""
    query_text = request.query_text

    # Validate that at least one of query_text or filter_text is provided
    if not query_text.strip() and not filter_text.strip():
        raise HTTPException(
            status_code=400,
            detail="At least one of 'query_text' (query) or 'filter_text' (filter) must be provided",
        )

    start_time = time.time()

    try:
        print(
            f"📝 Transcript search - Query: '{query_text[:50]}...' Filter: '{filter_text[:50]}...'"
        )

        # Use the simplified search function with filter support
        top_k = request.top_k or 100
        search_results = search_transcripts_simple(query_text, filter_text, top_k)

        if "error" in search_results:
            raise HTTPException(status_code=500, detail=search_results["error"])

        # Format results
        results = []
        for result in search_results["results"]:
            results.append(
                TranscriptResultItem(
                    video_id=result["video_id"],
                    text=result["text"],
                    frame_ids=result["frame_ids"],
                    start_time=result["start_time"],
                    end_time=result["end_time"],
                    score=result["score"],
                )
            )

        search_time_ms = (time.time() - start_time) * 1000

        return TranscriptSearchResponse(
            query=query_text,
            filter=filter_text,
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Transcript search failed: {str(e)}"
        )


@app.post("/search/summerization", response_model=SummerizationSearchResponse)
async def search_summerization(request: TranscriptSearchRequest):
    """Milvus-based summarization search endpoint with filtering support"""
    if search_summerizations_simple is None:
        raise HTTPException(
            status_code=503, detail="Summarization search service not available"
        )

    # Convert filter text to lowercase for consistent matching with database
    filter_text = request.filter_text.lower() if request.filter_text else ""
    query_text = request.query_text

    # Validate that at least one of query_text or filter_text is provided
    if not query_text.strip() and not filter_text.strip():
        raise HTTPException(
            status_code=400,
            detail="At least one of 'query_text' (query) or 'filter_text' (filter) must be provided",
        )

    start_time = time.time()

    try:
        print(
            f"📝 Summarization search - Query: '{query_text[:50]}...' Filter: '{filter_text[:50]}...'"
        )

        # Use the simplified search function with filter support
        top_k = request.top_k or 100
        search_results = search_summerizations_simple(query_text, filter_text, top_k)

        # Format results
        results = []
        for result in search_results:
            results.append(
                SummerizationResultItem(
                    video_id=result["video_id"],
                    sentence_id=result["sentence_id"],
                    text=result["text"],
                    score=result["score"],
                )
            )

        search_time_ms = (time.time() - start_time) * 1000

        return SummerizationSearchResponse(
            query=query_text,
            filter=filter_text,
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Summarization search failed: {str(e)}"
        )


@app.post("/search/temporal", response_model=SearchResponse)
async def search_temporal(request: TemporalSearchRequest):
    """
    Temporal search: Find videos where event 1 appears before event 2.
    
    Process:
    1. Perform two separate visual searches (3000 results each)
    2. Group results by video
    3. Rank videos based on how well they show event 1 → event 2 temporal sequence
    4. Return top_k results from the best-ranked videos
    """
    if encode_function is None or search_engine is None:
        raise HTTPException(
            status_code=503, detail="Visual search service not available"
        )

    start_time = time.time()

    try:
        print(f"🔍 Temporal search: Event 1: '{request.query1}' → Event 2: '{request.query2}'")
        
        # Step 1: Encode both queries and perform searches with 10000 results each
        print(f"   🔎 Searching for event 1 (10000 results)...")
        query_embedding1 = encode_function(request.query1)
        search_response1 = search_engine.textual_kis_search(query_embedding1, top_k=10000)
        
        if 'error' in search_response1:
            raise HTTPException(status_code=500, detail=f"Event 1 search error: {search_response1['error']}")
        
        print(f"   🔎 Searching for event 2 (10000 results)...")
        query_embedding2 = encode_function(request.query2)
        search_response2 = search_engine.textual_kis_search(query_embedding2, top_k=10000)
        
        if 'error' in search_response2:
            raise HTTPException(status_code=500, detail=f"Event 2 search error: {search_response2['error']}")

        # Step 2: Parse and group results by video
        print(f"   📊 Grouping results by video...")
        
        # Group event 1 results by video
        event1_by_video = {}
        for result in search_response1.get('results', []):
            result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
            video_id = result_dict.get("video_id", "")
            keyframe_id = result_dict.get("keyframe_id", "")
            frame_num = int(keyframe_id.split("_")[-1]) if "_" in keyframe_id else 0
            score = result_dict.get("score", 0.0)
            
            if video_id not in event1_by_video:
                event1_by_video[video_id] = []
            event1_by_video[video_id].append({
                'frame': frame_num,
                'score': score,
                'keyframe_id': keyframe_id
            })
        
        # Group event 2 results by video
        event2_by_video = {}
        for result in search_response2.get('results', []):
            result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
            video_id = result_dict.get("video_id", "")
            keyframe_id = result_dict.get("keyframe_id", "")
            frame_num = int(keyframe_id.split("_")[-1]) if "_" in keyframe_id else 0
            score = result_dict.get("score", 0.0)
            
            if video_id not in event2_by_video:
                event2_by_video[video_id] = []
            event2_by_video[video_id].append({
                'frame': frame_num,
                'score': score,
                'keyframe_id': keyframe_id
            })

        # Step 3: Rank videos based on temporal sequences
        print(f"   🎯 Ranking videos by temporal sequence quality...")
        
        video_rankings = []
        
        for video_id in event1_by_video:
            if video_id not in event2_by_video:
                continue
            
            event1_frames = sorted(event1_by_video[video_id], key=lambda x: x['frame'])
            event2_frames = sorted(event2_by_video[video_id], key=lambda x: x['frame'])
            
            # Find valid temporal pairs (event1 before event2, within max_frame_distance)
            valid_pairs = []
            
            for e1 in event1_frames:
                for e2 in event2_frames:
                    if e1['frame'] < e2['frame']:
                        frame_distance = e2['frame'] - e1['frame']
                        if frame_distance <= request.max_frame_distance:
                            # Calculate pair score: simple sum of individual similarity scores
                            # No distance penalty - events can be up to 5 minutes apart
                            pair_score = e1['score'] + e2['score']
                            
                            valid_pairs.append({
                                'event1_frame': e1['frame'],
                                'event1_keyframe_id': e1['keyframe_id'],
                                'event1_score': e1['score'],
                                'event2_frame': e2['frame'],
                                'event2_keyframe_id': e2['keyframe_id'],
                                'event2_score': e2['score'],
                                'frame_distance': frame_distance,
                                'pair_score': pair_score
                            })
            
            if valid_pairs:
                # Sort pairs by score (best first)
                valid_pairs.sort(key=lambda x: x['pair_score'], reverse=True)
                best_pair = valid_pairs[0]
                
                # Calculate video ranking score
                # Consider: best pair score, number of valid pairs, average scores
                num_pairs = len(valid_pairs)
                avg_event1_score = sum(p['event1_score'] for p in valid_pairs[:10]) / min(10, num_pairs)
                avg_event2_score = sum(p['event2_score'] for p in valid_pairs[:10]) / min(10, num_pairs)
                
                video_score = (
                    best_pair['pair_score'] * 10.0 +  # Best pair is most important
                    (avg_event1_score + avg_event2_score) * 5.0  # Average quality
                    # min(num_pairs / 10.0, 3.0)  # Bonus for multiple valid pairs (capped)
                )
                
                video_rankings.append({
                    'video_id': video_id,
                    'video_score': video_score,
                    'best_pair': best_pair,
                    'num_pairs': num_pairs,
                    'all_pairs': valid_pairs
                })
        
        # Sort videos by ranking score (best first)
        video_rankings.sort(key=lambda x: x['video_score'], reverse=True)
        
        print(f"   ✅ Found {len(video_rankings)} videos with valid temporal sequences")
        
        # Step 5: Collect results from top-ranked videos (grouped by video)
        results = []
        
        for video_rank in video_rankings:
            video_id = video_rank['video_id']
            video_frames = []
            seen_in_video = set()
            
            # Collect all frames from best pairs in this video
            for pair in video_rank['all_pairs']:
                # Add event 1 frame (pad to 6 digits for frontend compatibility)
                if pair['event1_frame'] not in seen_in_video:
                    seen_in_video.add(pair['event1_frame'])
                    frame1_padded = str(pair['event1_frame']).zfill(6)
                    video_frames.append({
                        'frame_id': frame1_padded,
                        'frame_num': pair['event1_frame'],
                        'pair_score': pair['pair_score']
                    })
                
                # Add event 2 frame (pad to 6 digits for frontend compatibility)
                if pair['event2_frame'] not in seen_in_video:
                    seen_in_video.add(pair['event2_frame'])
                    frame2_padded = str(pair['event2_frame']).zfill(6)
                    video_frames.append({
                        'frame_id': frame2_padded,
                        'frame_num': pair['event2_frame'],
                        'pair_score': pair['pair_score']
                    })
                
                # Stop collecting frames from this video if we have enough
                if len(video_frames) >= 20:  # Max 20 frames per video
                    break
            
            # Sort frames within video by frame number (temporal order)
            video_frames.sort(key=lambda x: x['frame_num'])
            
            # Add all frames from this video to results
            for frame in video_frames:
                results.append(SearchResultItem(
                    video_id=video_id,
                    frame_id=frame['frame_id']
                ))
            
            # Stop if we have enough total results
            if len(results) >= request.top_k:
                break
        
        # Trim to requested top_k
        results = results[:request.top_k]
        
        search_time_ms = (time.time() - start_time) * 1000
        
        print(f"   ✅ Returning {len(results)} temporal results in {search_time_ms:.1f}ms")

        return SearchResponse(
            query=f"{request.query1} → {request.query2}",
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms,
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Temporal search failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Temporal search failed: {str(e)}")


# Legacy endpoint for backward compatibility
@app.post("/search", response_model=SearchResponse)
async def search_legacy(request: SearchRequest):
    """Legacy search endpoint (defaults to visual search)"""
    return await search_visual(request)


@app.get("/")
async def root():
    """Root endpoint with service information"""
    return {
        "message": "Combined AIC Search API (Milvus-based)",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health",
        "features": {
            "visual_search": "Semantic search using PE-Core-bigG-14-448 embeddings",
            "transcript_search": "Semantic search with optional text filtering",
            "filtering": "Filter transcript results by text content",
        },
        "endpoints": {
            "visual_search": "/search/visual",
            "transcript_search": "/search/transcript",
            "legacy_search": "/search",
        },
        "usage_examples": {
            "transcript_search": {
                "semantic_only": {
                    "text": "người đi bộ trong công viên",
                    "filter_text": "",
                    "top_k": 10,
                },
                "filter_only": {"text": "", "filter_text": "xe hơi", "top_k": 10},
                "combined": {
                    "text": "người đi bộ",
                    "filter_text": "công viên",
                    "top_k": 10,
                },
            }
        },
    }


def main():
    """Main function to run the service"""
    parser = argparse.ArgumentParser(description="Combined AIC Search Service (Milvus)")
    parser.add_argument(
        "--port", type=int, default=8000, help="Port to run the service on"
    )
    parser.add_argument(
        "--cpu-only", action="store_true", help="Force CPU-only mode for models"
    )

    args = parser.parse_args()

    # Set environment variable for CPU-only mode
    if args.cpu_only:
        os.environ["FORCE_CPU"] = "true"

    print(f"🚀 Starting Combined AIC Search Service (Milvus) on port {args.port}")
    print("📝 This version uses Milvus for both visual and transcript search")

    uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="info")


if __name__ == "__main__":
    main()
