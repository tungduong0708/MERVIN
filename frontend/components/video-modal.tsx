"use client";

import { useEffect, useState } from "react";
import YouTube, { YouTubeProps } from "react-youtube";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";

interface VideoModalProps {
  videoInfo: {
    src: string;
    startTime: number;
    videoIdx: string;
  } | null;
  onClose: () => void;
}

export default function VideoModal({ videoInfo, onClose }: VideoModalProps) {
  const [startSeconds, setStartSeconds] = useState<number | null>(null);
  const [fps, setFps] = useState<number>(30);
  const [player, setPlayer] = useState<any>(null);
  const [currentFrame, setCurrentFrame] = useState<number>(0);

  useEffect(() => {
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onClose]);

  useEffect(() => {
    if (!videoInfo) return;

    const fetchFps = async () => {
      try {
        const res = await fetch("/fps_values.json");
        if (!res.ok) throw new Error("FPS file not found");
        const fpsMap: Record<string, number> = await res.json();
        const videoFps = fpsMap[videoInfo.videoIdx] || 30;
        setFps(videoFps);
        const seconds = videoInfo.startTime / videoFps;
        setStartSeconds(seconds);
      } catch (err) {
        console.error("Error loading FPS:", err);
        setStartSeconds(videoInfo.startTime / 30);
        setFps(30);
      }
    };

    fetchFps();
  }, [videoInfo]);

  useEffect(() => {
    if (!player) return;
    const interval = setInterval(() => {
      const time = player.getCurrentTime?.();
      if (time !== undefined) {
        setCurrentFrame(Math.floor(time * fps));
      }
    }, 200);
    return () => clearInterval(interval);
  }, [player, fps]);

  if (!videoInfo) return null;

  const url = new URL(videoInfo.src);
  const videoId = url.searchParams.get("v") || videoInfo.src;

  const opts: YouTubeProps["opts"] = {
    width: "100%",
    height: "100%",
    playerVars: {
      autoplay: 1,
      start: startSeconds ? Math.floor(startSeconds) : 0,
      controls: 1,
    },
  };

  const onReady: YouTubeProps["onReady"] = (event) => {
    setPlayer(event.target);
  };

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4"
      onClick={onClose}
    >
      <div
        className="bg-white rounded-xl relative shadow-2xl flex flex-col items-center p-6 border border-gray-200"
        onClick={(e) => e.stopPropagation()}
      >
        <Button
          variant="ghost"
          size="icon"
          className="absolute -top-3 -right-3 z-10 bg-white hover:bg-red-500 hover:text-white rounded-full border border-gray-300 shadow-lg transition-colors"
          onClick={onClose}
        >
          <X className="w-4 h-4" />
        </Button>

        {startSeconds === null ? (
          <p className="text-muted-foreground p-4">Loading...</p>
        ) : (
          <>
            <div
              className="relative w-[80vw] max-w-[1280px] rounded-lg overflow-hidden"
              style={{ paddingTop: "45%" }}
            >
              <div className="absolute inset-0 [&>div]:w-full [&>div]:h-full [&_iframe]:w-full [&_iframe]:h-full">
                <YouTube videoId={videoId} opts={opts} onReady={onReady} />
              </div>
            </div>
            <div className="flex items-center gap-6 mt-5 px-4 py-3 bg-gray-100 rounded-lg text-sm">
              <span className="flex items-center gap-2">
                <span className="text-gray-500">Video:</span>
                <span className="font-medium text-gray-900">
                  {videoInfo.videoIdx}
                </span>
              </span>
              <span className="w-px h-4 bg-gray-300" />
              <span className="flex items-center gap-2">
                <span className="text-gray-500">Start Frame:</span>
                <span className="font-medium text-gray-900">
                  {videoInfo.startTime}
                </span>
              </span>
              <span className="w-px h-4 bg-gray-300" />
              <span className="flex items-center gap-2">
                <span className="text-gray-500">Current Frame:</span>
                <span className="font-medium text-emerald-600">
                  {currentFrame}
                </span>
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
