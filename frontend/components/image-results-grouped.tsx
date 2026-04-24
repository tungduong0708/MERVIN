"use client";

import VideoFrameCarousel from "@/components/video-frame-carousel";
import type { SearchResult } from "@/app/page";

interface ImageResultsGroupedProps {
  results: SearchResult[];
  onRerank: (result: SearchResult) => void;
  onVideoPlay: (watchUrl: string, frameNum: number, videoId: string) => void;
}

export default function ImageResultsGrouped({
  results,
  onRerank,
  onVideoPlay,
}: ImageResultsGroupedProps) {
  const groupedByVideo = results.reduce((acc, result) => {
    const videoId = result.video_id;
    if (!acc[videoId]) {
      acc[videoId] = [];
    }
    acc[videoId].push(result);
    return acc;
  }, {} as Record<string, SearchResult[]>);

  if (results.length === 0) {
    return null;
  }

  return (
    <div className="p-4 space-y-8">
      {Object.entries(groupedByVideo)
        .sort(([videoA], [videoB]) => videoA.localeCompare(videoB))
        .map(([videoId, frames]) => (
          <VideoFrameCarousel
            key={videoId}
            videoId={videoId}
            frames={frames}
            onRerank={onRerank}
            onVideoPlay={onVideoPlay}
          />
        ))}
    </div>
  );
}
