"use client";

import { useState, Suspense } from "react";
import SearchSidebar from "@/components/search-sidebar";
import ResultsArea from "@/components/results-area";
import VideoModal from "@/components/video-modal";

export type SearchMode = "image" | "transcript" | "temporal" | "summarization";

export interface SearchResult {
  video_id: string;
  frame_id: string;
}

export interface TranscriptResult {
  video_id: string;
  text: string;
  frame_ids: number[];
  start_time: number;
  end_time: number;
  score: number;
}

export interface SummarizationResult {
  video_id: string;
  sentence_id: number;
  text: string;
  score: number;
}

function HomeContent() {
  const [mode, setMode] = useState<SearchMode>("image");
  const [imageResults, setImageResults] = useState<SearchResult[]>([]);
  const [temporalResults, setTemporalResults] = useState<SearchResult[]>([]);
  const [transcriptResults, setTranscriptResults] = useState<
    TranscriptResult[]
  >([]);
  const [summarizationResults, setSummarizationResults] = useState<
    SummarizationResult[]
  >([]);
  const [imageRerankReference, setImageRerankReference] =
    useState<SearchResult | null>(null);
  const [temporalRerankReference, setTemporalRerankReference] =
    useState<SearchResult | null>(null);

  // Video playback state
  const [playingVideo, setPlayingVideo] = useState<{
    src: string;
    startTime: number;
    videoIdx: string;
  } | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Separate queries for each mode
  const [imageQuery, setImageQuery] = useState("");
  const [transcriptQuery, setTranscriptQuery] = useState("");
  const [transcriptFilter, setTranscriptFilter] = useState("");
  const [temporalQuery1, setTemporalQuery1] = useState("");
  const [temporalQuery2, setTemporalQuery2] = useState("");
  const [summarizationQuery, setSummarizationQuery] = useState("");
  const [summarizationFilter, setSummarizationFilter] = useState("");

  const handleSearch = async (
    query: string,
    filterText?: string,
    query2?: string
  ) => {
    // Clear rerank reference when doing a new search
    if (mode === "image") {
      setImageRerankReference(null);
      setImageQuery(query);
    } else if (mode === "temporal") {
      setTemporalRerankReference(null);
      setTemporalQuery1(query);
      setTemporalQuery2(query2 || "");
    } else if (mode === "transcript") {
      setTranscriptQuery(query);
      setTranscriptFilter(filterText || "");
    } else if (mode === "summarization") {
      setSummarizationQuery(query);
      setSummarizationFilter(filterText || "");
    }

    setIsLoading(true);
    setError(null);
    try {
      // Real API calls
      if (mode === "transcript") {
        const response = await fetch("/api/search/transcript", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query_text: query,
            filter_text: filterText || "",
            top_k: 100,
          }),
        });
        if (!response.ok) throw new Error(`API error: ${response.status}`);
        const data = await response.json();
        setTranscriptResults(data.results || []);
      } else if (mode === "temporal") {
        const response = await fetch("/api/search/temporal", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query1: query,
            query2: query2 || query,
            top_k: 100,
          }),
        });
        if (!response.ok) throw new Error(`API error: ${response.status}`);
        const data = await response.json();
        setTemporalResults(data.results || []);
      } else if (mode === "summarization") {
        const response = await fetch("/api/search/summarization", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query_text: query,
            filter_text: filterText || "",
            top_k: 100,
          }),
        });
        if (!response.ok) throw new Error(`API error: ${response.status}`);
        const data = await response.json();
        setSummarizationResults(data.results || []);
        // Don't update image/transcript results - keep previous mode's display
      } else {
        // image mode
        const response = await fetch("/api/search/visual", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query: query,
            top_k: 100,
          }),
        });
        if (!response.ok) throw new Error(`API error: ${response.status}`);
        const data = await response.json();
        setImageResults(data.results || []);
      }
    } catch (error) {
      console.error("[v0] Search failed:", error);
      setError("Search failed. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleVideoPlay = (
    watchUrl: string,
    frameNum: number,
    videoId: string
  ) => {
    setPlayingVideo({
      src: watchUrl,
      startTime: frameNum,
      videoIdx: videoId,
    });
  };

  const handleRerank = async (result: SearchResult) => {
    // Set rerank reference based on current mode
    if (mode === "temporal") {
      setTemporalRerankReference(result);
    } else {
      setImageRerankReference(result);
    }

    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/search/rerank", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: result.video_id,
          frame_id: result.frame_id,
          top_k: 100,
        }),
      });
      if (!response.ok) throw new Error(`API error: ${response.status}`);
      const data = await response.json();

      // Update results based on current mode
      if (mode === "temporal") {
        setTemporalResults(data.results || []);
      } else {
        setImageResults(data.results || []);
      }
    } catch (error) {
      console.error("[v0] Rerank failed:", error);
      setError("Rerank failed. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-background">
      <SearchSidebar
        mode={mode}
        onModeChange={setMode}
        onSearch={handleSearch}
        rerankReference={
          mode === "temporal" ? temporalRerankReference : imageRerankReference
        }
        summarizationResults={
          mode === "summarization" ? summarizationResults : []
        }
        isLoading={isLoading}
        error={error}
        // Pass mode-specific queries
        searchQuery={
          mode === "image"
            ? imageQuery
            : mode === "transcript"
            ? transcriptQuery
            : mode === "temporal"
            ? temporalQuery1
            : summarizationQuery
        }
        filterText={
          mode === "transcript"
            ? transcriptFilter
            : mode === "summarization"
            ? summarizationFilter
            : ""
        }
        query2={mode === "temporal" ? temporalQuery2 : ""}
      />
      <ResultsArea
        mode={mode}
        imageResults={imageResults}
        temporalResults={temporalResults}
        transcriptResults={transcriptResults}
        onRerank={handleRerank}
        onVideoPlay={handleVideoPlay}
        isLoading={isLoading}
        error={error}
      />
      <VideoModal
        videoInfo={playingVideo}
        onClose={() => setPlayingVideo(null)}
      />
    </div>
  );
}

export default function Home() {
  return (
    <Suspense fallback={null}>
      <HomeContent />
    </Suspense>
  );
}
