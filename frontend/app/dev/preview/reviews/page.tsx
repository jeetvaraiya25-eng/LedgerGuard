import { notFound } from "next/navigation"

import { ReviewWorkspace } from "@/components/reviews/review-workspace"
import { previewReview, previewSupersededReview } from "@/lib/fixtures/preview-data"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <ReviewWorkspace previewItems={[previewReview, previewSupersededReview]} />
}
