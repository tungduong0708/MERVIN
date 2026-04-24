"use client"

import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { RotateCcw } from "lucide-react"
import type { SearchResult } from "@/app/page"

interface ImageResultsGridProps {
  results: SearchResult[]
  onRerank: (result: SearchResult) => void
}

export default function ImageResultsGrid({ results, onRerank }: ImageResultsGridProps) {
  const getKeyframeUrl = (videoId: string, frameId: string): string => {
    const batch = videoId.split("_")[0]
    return `http://27.64.24.96:3001/keyframes/k?path=${batch}/${videoId}/${frameId}.jpg`
  }

  if (results.length === 0) {
    return null
  }

  return (
    <div className="p-4 grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 auto-rows-max">
      {results.map((result, idx) => (
        <Card key={idx} className="relative group overflow-hidden bg-card hover:shadow-lg transition-shadow">
          <div className="aspect-video relative overflow-hidden bg-muted">
            <img
              src={getKeyframeUrl(result.video_id, result.frame_id) || "/placeholder.svg"}
              alt={`Frame ${result.frame_id}`}
              className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
              onError={(e) => {
                const img = e.currentTarget as HTMLImageElement
                img.src = "/video-frame.png"
              }}
            />
          </div>

          {/* Card Content */}
          <div className="p-2">
            <p className="text-xs font-semibold text-card-foreground truncate">{result.video_id}</p>
            <p className="text-xs text-muted-foreground truncate">Frame {result.frame_id}</p>
          </div>

          {/* Rerank Button - Top Right */}
          <Button
            size="sm"
            variant="secondary"
            className="absolute top-2 right-2 h-8 w-8 p-0 opacity-0 group-hover:opacity-100 transition-opacity"
            onClick={() => onRerank(result)}
            title="Rerank by this image"
          >
            <RotateCcw className="w-4 h-4" />
          </Button>
        </Card>
      ))}
    </div>
  )
}
