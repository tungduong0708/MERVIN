"use client";

import { useState, useEffect } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { TranscriptResult } from "@/app/page";

interface TranscriptResultsGroupedProps {
  results: TranscriptResult[];
  onVideoPlay: (watchUrl: string, frameNum: number, videoId: string) => void;
}

export default function TranscriptResultsGrouped({
  results,
  onVideoPlay,
}: TranscriptResultsGroupedProps) {
  const [watchUrls, setWatchUrls] = useState<Record<string, string>>({});
  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const getFrameImageUrl = (videoId: string, frameId: number): string => {
    const batch = videoId.split("_")[0];
    const paddedFrameId = String(frameId).padStart(6, "0");
    return `http://27.64.24.96:3001/keyframes/k?path=${batch}/${videoId}/${paddedFrameId}.jpg`;
  };

  const groupedByVideo = results.reduce((acc, result) => {
    const videoId = result.video_id;
    if (!acc[videoId]) {
      acc[videoId] = [];
    }
    acc[videoId].push(result);
    return acc;
  }, {} as Record<string, TranscriptResult[]>);

  // Fetch watch URLs for all videos
  useEffect(() => {
    const videoIds = Object.keys(groupedByVideo);
    videoIds.forEach(async (videoId) => {
      if (!watchUrls[videoId]) {
        try {
          const res = await fetch(`/assets/media-info/${videoId}.json`);
          if (res.ok) {
            const data = await res.json();
            setWatchUrls((prev) => ({ ...prev, [videoId]: data.watch_url }));
          }
        } catch (err) {
          console.error("Error loading video metadata:", err);
        }
      }
    });
  }, [groupedByVideo]);

  if (results.length === 0) {
    return null;
  }

  return (
    <div className="p-4 space-y-6">
      {Object.entries(groupedByVideo)
        .sort(([videoA], [videoB]) => videoA.localeCompare(videoB))
        .map(([videoId, videoResults]) => (
          <div key={videoId} className="space-y-3">
            {/* Video Header */}
            <div>
              <h3 className="font-semibold text-foreground">
                Video: {videoId}
              </h3>
              <p className="text-sm text-muted-foreground">
                {videoResults.length} results found
              </p>
            </div>

            {/* Transcript Results with Images in Carousel */}
            <div className="space-y-3">
              {videoResults.map((result, idx) => {
                const carouselId = `transcript-carousel-${videoId}-${idx}`;
                const [scrollPosition, setScrollPosition] = useState(0);

                const scroll = (direction: "left" | "right") => {
                  const container = document.getElementById(carouselId);
                  if (!container) return;

                  const scrollAmount = 400;
                  const newPosition =
                    direction === "left"
                      ? Math.max(0, scrollPosition - scrollAmount)
                      : scrollPosition + scrollAmount;

                  container.scrollTo({
                    left: newPosition,
                    behavior: "smooth",
                  });
                  setScrollPosition(newPosition);
                };

                return (
                  <Card
                    key={idx}
                    className="p-4 bg-card hover:shadow-md transition-shadow"
                  >
                    <p className="text-sm text-card-foreground mb-3">
                      {result.text}
                    </p>

                    <div className="relative group">
                      {/* Scrollable Container */}
                      <div
                        id={carouselId}
                        className="flex gap-3 overflow-x-auto scroll-smooth pb-2"
                        style={{ scrollBehavior: "smooth" }}
                      >
                        {[...result.frame_ids]
                          .sort((a, b) => a - b)
                          .map((frameId, frameIdx) => (
                            <div
                              key={frameIdx}
                              className="flex-shrink-0 flex flex-col items-center"
                            >
                              <div
                                className="relative w-40 h-28 bg-muted rounded overflow-hidden mb-1 cursor-pointer"
                                onClick={() => {
                                  const watchUrl = watchUrls[result.video_id];
                                  if (watchUrl) {
                                    onVideoPlay(
                                      watchUrl,
                                      frameId,
                                      result.video_id
                                    );
                                  }
                                }}
                              >
                                <img
                                  src={getFrameImageUrl(
                                    result.video_id,
                                    frameId
                                  )}
                                  alt={`Frame ${frameId} from ${result.video_id}`}
                                  className="w-full h-full object-cover"
                                  onError={(e) => {
                                    const img =
                                      e.currentTarget as HTMLImageElement;
                                    img.src = "/video-frame.png";
                                  }}
                                />
                              </div>
                              <p className="text-xs text-muted-foreground text-center">
                                Frame {String(frameId).padStart(6, "0")}
                              </p>
                            </div>
                          ))}
                      </div>

                      {/* Navigation Buttons */}
                      <Button
                        size="sm"
                        variant="ghost"
                        className="absolute left-0 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background/80 hover:bg-background"
                        onClick={() => scroll("left")}
                      >
                        <ChevronLeft className="w-4 h-4" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="absolute right-0 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-background/80 hover:bg-background"
                        onClick={() => scroll("right")}
                      >
                        <ChevronRight className="w-4 h-4" />
                      </Button>
                    </div>

                    <div className="mt-3 pt-3 border-t border-border">
                      <p className="text-xs text-muted-foreground">
                        {formatTime(result.start_time)} -{" "}
                        {formatTime(result.end_time)}
                      </p>
                    </div>
                  </Card>
                );
              })}
            </div>
          </div>
        ))}
    </div>
  );
}
