"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Alert, AlertDescription } from "@/components/ui/alert";
import type { SearchMode, SearchResult, SummarizationResult } from "@/app/page";

interface SearchSidebarProps {
  mode: SearchMode;
  onModeChange: (mode: SearchMode) => void;
  onSearch: (query: string, filterText?: string, query2?: string) => void;
  rerankReference: SearchResult | null;
  summarizationResults: SummarizationResult[];
  isLoading: boolean;
  error?: string | null;
  searchQuery: string;
  filterText: string;
  query2: string;
}

export default function SearchSidebar({
  mode,
  onModeChange,
  onSearch,
  rerankReference,
  summarizationResults,
  isLoading,
  error,
  searchQuery: parentSearchQuery,
  filterText: parentFilterText,
  query2: parentQuery2,
}: SearchSidebarProps) {
  const [searchQuery, setSearchQuery] = useState(parentSearchQuery);
  const [filterText, setFilterText] = useState(parentFilterText);
  const [query2, setQuery2] = useState(parentQuery2);

  // Update local state when parent values change (mode switch)
  useEffect(() => {
    setSearchQuery(parentSearchQuery);
    setFilterText(parentFilterText);
    setQuery2(parentQuery2);
  }, [parentSearchQuery, parentFilterText, parentQuery2]);

  const handleSearchClick = () => {
    if (mode === "temporal") {
      if (searchQuery.trim() && query2.trim()) {
        onSearch(searchQuery, "", query2);
      }
    } else if (searchQuery.trim()) {
      onSearch(searchQuery, filterText);
    }
  };

  const getKeyframeUrl = (videoId: string, frameId: string): string => {
    const batch = videoId.split("_")[0];
    return `http://27.64.24.96:3001/keyframes/k?path=${batch}/${videoId}/${frameId}.jpg`;
  };

  return (
    <div className="w-80 border-r border-border bg-sidebar flex flex-col overflow-hidden">
      {/* Header */}
      <div className="p-6 border-b border-border">
        <h1 className="text-2xl font-bold text-sidebar-foreground mb-4">
          Event Retrieval
        </h1>

        {/* Mode Tabs */}
        <Tabs
          value={mode}
          onValueChange={(value) => onModeChange(value as SearchMode)}
        >
          <TabsList className="w-full grid grid-cols-4 mb-6">
            <TabsTrigger value="image" className="text-xs">
              Image
            </TabsTrigger>
            <TabsTrigger value="transcript" className="text-xs">
              Transcript
            </TabsTrigger>
            <TabsTrigger value="temporal" className="text-xs">
              Temporal
            </TabsTrigger>
            <TabsTrigger value="summarization" className="text-xs">
              Summary
            </TabsTrigger>
          </TabsList>
        </Tabs>

        {/* Search Input */}
        <div className="space-y-3">
          {/* Temporal Mode - Two Queries */}
          {mode === "temporal" ? (
            <>
              <Input
                placeholder="First scene (Event 1)..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyPress={(e) => e.key === "Enter" && handleSearchClick()}
                className="bg-background text-foreground"
              />
              <Input
                placeholder="Second scene (Event 2)..."
                value={query2}
                onChange={(e) => setQuery2(e.target.value)}
                onKeyPress={(e) => e.key === "Enter" && handleSearchClick()}
                className="bg-background text-foreground"
              />
            </>
          ) : (
            <Input
              placeholder="Enter search query..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === "Enter" && handleSearchClick()}
              className="bg-background text-foreground"
            />
          )}

          {/* Filter Input for Transcript Mode */}
          {mode === "transcript" && (
            <Input
              placeholder="Filter by keyword..."
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              className="bg-background text-foreground"
            />
          )}

          <Button
            onClick={handleSearchClick}
            disabled={
              isLoading ||
              (mode === "temporal"
                ? !searchQuery.trim() || !query2.trim()
                : !searchQuery.trim())
            }
            className="w-full bg-sidebar-primary text-sidebar-primary-foreground hover:opacity-90"
          >
            {isLoading ? "Searching..." : "Search"}
          </Button>

          {/* Error Message */}
          {error && (
            <Alert className="bg-destructive/10 border-destructive">
              <AlertDescription className="text-destructive text-xs">
                {error}
              </AlertDescription>
            </Alert>
          )}
        </div>
      </div>

      {/* Reranking Panel */}
      {rerankReference && mode !== "transcript" && mode !== "summarization" && (
        <div className="p-4 border-b border-border bg-card">
          <h3 className="text-sm font-semibold text-card-foreground mb-3">
            Rerank Reference
          </h3>
          <Card className="p-3 bg-background">
            <img
              src={
                getKeyframeUrl(
                  rerankReference.video_id,
                  rerankReference.frame_id
                ) || "/placeholder.svg"
              }
              alt="Rerank reference"
              className="w-full aspect-video object-cover rounded mb-2"
            />
            <p className="text-xs text-muted-foreground">
              {rerankReference.video_id} - Frame {rerankReference.frame_id}
            </p>
          </Card>
        </div>
      )}

      {/* Summarization Results Panel */}
      {mode === "summarization" && summarizationResults.length > 0 && (
        <div className="flex-1 overflow-auto p-4 space-y-1.5">
          <h3 className="text-sm font-semibold text-sidebar-foreground mb-2">
            Summaries
          </h3>
          {summarizationResults.map((result, idx) => (
            <Card key={idx} className="p-3 bg-background">
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-semibold text-sidebar-foreground">
                  {result.video_id}
                </p>
                <p className="text-xs text-muted-foreground flex-shrink-0">
                  {result.score.toFixed(2)}
                </p>
              </div>
              <p className="text-xs text-muted-foreground leading-relaxed">
                {result.text}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
