"use client";

import { useState, useEffect } from "react";
import { ChevronLeft, ChevronRight, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { SearchResult } from "@/app/page";

interface VideoFrameCarouselProps {
  videoId: string;
  frames: SearchResult[];
  onRerank: (result: SearchResult) => void;
  onVideoPlay: (watchUrl: string, frameNum: number, videoId: string) => void;
}

export default function VideoFrameCarousel({
  videoId,
  frames,
  onRerank,
  onVideoPlay,
}: VideoFrameCarouselProps) {
  const [scrollPosition, setScrollPosition] = useState(0);
  const [watchUrl, setWatchUrl] = useState<string | null>(null);

  // Fetch video metadata
  useEffect(() => {
    const fetchMeta = async () => {
      try {
        const res = await fetch(`/assets/media-info/${videoId}.json`);
        if (res.ok) {
          const data = await res.json();
          setWatchUrl(data.watch_url);
        }
      } catch (err) {
        console.error("Error loading video metadata:", err);
      }
    };
    fetchMeta();
  }, [videoId]);

  const getKeyframeUrl = (videoId: string, frameId: string): string => {
    const batch = videoId.split("_")[0];
    return `http://27.64.24.96:3001/keyframes/k?path=${batch}/${videoId}/${frameId}.jpg`;
  };

  const scroll = (direction: "left" | "right") => {
    const container = document.getElementById(`carousel-${videoId}`);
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
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-foreground">Video: {videoId}</h3>
          <p className="text-sm text-muted-foreground">
            {frames.length} frames found
          </p>
        </div>
      </div>

      <div className="relative group">
        {/* Carousel Container */}
        <div
          id={`carousel-${videoId}`}
          className="flex gap-3 overflow-x-auto scroll-smooth pb-2"
          style={{ scrollBehavior: "smooth" }}
        >
          {[...frames]
            .sort((a, b) => parseInt(a.frame_id) - parseInt(b.frame_id))
            .map((frame, idx) => (
              <div
                key={idx}
                className="relative group/frame flex-shrink-0 flex flex-col items-center"
              >
                <div
                  className="relative w-40 h-28 bg-muted rounded overflow-hidden mb-1 cursor-pointer"
                  onClick={() => {
                    if (watchUrl) {
                      onVideoPlay(
                        watchUrl,
                        parseInt(frame.frame_id),
                        frame.video_id
                      );
                    }
                  }}
                >
                  <img
                    src={
                      getKeyframeUrl(frame.video_id, frame.frame_id) ||
                      "/placeholder.svg"
                    }
                    alt={`Frame ${frame.frame_id}`}
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      const img = e.currentTarget as HTMLImageElement;
                      img.src = "/video-frame.png";
                    }}
                  />

                  {/* Rerank Button */}
                  <Button
                    size="sm"
                    variant="secondary"
                    className="absolute top-2 right-2 h-7 w-7 p-0 opacity-0 group-hover/frame:opacity-100 transition-opacity"
                    onClick={(e) => {
                      e.stopPropagation();
                      onRerank(frame);
                    }}
                    title="Rerank by this image"
                  >
                    <RotateCcw className="w-3 h-3" />
                  </Button>
                </div>

                <p className="text-xs text-muted-foreground text-center">
                  Frame {frame.frame_id}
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
    </div>
  );
}
