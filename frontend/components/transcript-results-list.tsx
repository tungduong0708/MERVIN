"use client"

import { Card } from "@/components/ui/card"
import type { TranscriptResult } from "@/app/page"

interface TranscriptResultsListProps {
  results: TranscriptResult[]
}

export default function TranscriptResultsList({ results }: TranscriptResultsListProps) {
  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60)
    const secs = Math.floor(seconds % 60)
    return `${mins}:${secs.toString().padStart(2, "0")}`
  }

  if (results.length === 0) {
    return null
  }

  return (
    <div className="p-4 space-y-3">
      {results.map((result, idx) => (
        <Card key={idx} className="p-4 bg-card hover:shadow-md transition-shadow">
          <div className="flex justify-between items-start mb-2">
            <div>
              <p className="font-semibold text-card-foreground">{result.video_id}</p>
              <p className="text-sm text-muted-foreground">
                {formatTime(result.start_time)} - {formatTime(result.end_time)}
              </p>
            </div>
            <p className="text-sm font-medium text-primary">{result.score.toFixed(2)}</p>
          </div>
          <p className="text-sm text-card-foreground line-clamp-3">{result.text}</p>
        </Card>
      ))}
    </div>
  )
}
