export async function POST(request: Request) {
  try {
    const body = await request.json()

    const backendUrl = "http://27.64.24.96:8000/search/temporal"
    console.log("[v0] Sending temporal search request:", {
      query1: body.query1,
      query2: body.query2,
      top_k: body.top_k,
      max_frame_distance: body.max_frame_distance,
    })

    const response = await fetch(backendUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query1: body.query1 || "",
        query2: body.query2 || "",
        top_k: body.top_k || 100,
        max_frame_distance: body.max_frame_distance || 9000,
      }),
    })

    const responseText = await response.text()

    let data
    try {
      data = JSON.parse(responseText)
    } catch (e) {
      console.log("[v0] API returned non-JSON response:", responseText.substring(0, 100))
      return Response.json(
        {
          results: [],
          error: "Backend API returned invalid response",
        },
        { status: 500 },
      )
    }

    if (!response.ok) {
      console.log("[v0] API error:", response.status, data)
      return Response.json({ results: [], error: data?.detail || "API error" }, { status: response.status })
    }

    return Response.json(data)
  } catch (error) {
    console.log("[v0] API fetch error:", error)
    return Response.json(
      {
        results: [],
        error: error instanceof Error ? error.message : "Failed to fetch results",
      },
      { status: 500 },
    )
  }
}
