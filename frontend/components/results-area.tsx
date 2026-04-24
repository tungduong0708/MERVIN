"use client";

import { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import ImageResultsGrouped from "@/components/image-results-grouped";
import TranscriptResultsGrouped from "@/components/transcript-results-grouped";
import type { SearchMode, SearchResult, TranscriptResult } from "@/app/page";

interface ResultsAreaProps {
  mode: SearchMode;
  imageResults: SearchResult[];
  temporalResults: SearchResult[];
  transcriptResults: TranscriptResult[];
  onRerank: (result: SearchResult) => void;
  onVideoPlay: (watchUrl: string, frameNum: number, videoId: string) => void;
  isLoading: boolean;
  error?: string | null;
}

export default function ResultsArea({
  mode,
  imageResults,
  temporalResults,
  transcriptResults,
  onRerank,
  onVideoPlay,
  isLoading,
  error,
}: ResultsAreaProps) {
  // Track the last active display mode (excluding summarization)
  const [displayMode, setDisplayMode] = useState<SearchMode>(
    mode === "summarization" ? "image" : mode
  );

  useEffect(() => {
    // Only update display mode when switching to non-summarization modes
    if (mode !== "summarization") {
      setDisplayMode(mode);
    }
  }, [mode]);

  // Get the correct results based on display mode
  const currentResults =
    displayMode === "temporal" ? temporalResults : imageResults;

  return (
    <div className="flex-1 bg-background overflow-hidden flex flex-col">
      {/* Results Header */}
      <div className="p-4 border-b border-border">
        <h2 className="text-lg font-semibold text-foreground">
          {displayMode === "transcript"
            ? "Transcript Results"
            : displayMode === "temporal"
            ? "Temporal Results"
            : "Image Results"}
        </h2>
      </div>

      {/* Results Container */}
      <div className="flex-1 overflow-auto">
        {error && (
          <div className="p-4">
            <Alert className="bg-destructive/10 border-destructive">
              <AlertDescription className="text-destructive">
                {error}
              </AlertDescription>
            </Alert>
          </div>
        )}

        {isLoading && (
          <div className="flex items-center justify-center h-full">
            <Loader2 className="w-8 h-8 animate-spin text-primary" />
          </div>
        )}

        {!isLoading && displayMode === "transcript" && (
          <TranscriptResultsGrouped
            results={transcriptResults}
            onVideoPlay={onVideoPlay}
          />
        )}

        {!isLoading &&
          (displayMode === "image" || displayMode === "temporal") && (
            <ImageResultsGrouped
              results={currentResults}
              onRerank={onRerank}
              onVideoPlay={onVideoPlay}
            />
          )}

        {!isLoading &&
          !error &&
          imageResults.length === 0 &&
          temporalResults.length === 0 &&
          transcriptResults.length === 0 && (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              <p>Enter a search query to get started</p>
            </div>
          )}
      </div>
    </div>
  );
}
