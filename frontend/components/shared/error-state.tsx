import { CircleAlert } from "lucide-react"

export function ErrorState({
  title = "Something went wrong",
  description,
}: {
  title?: string
  description: string
}) {
  return (
    <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 px-5 py-4">
      <div className="flex items-start gap-3">
        <CircleAlert aria-hidden="true" className="mt-1 size-5 shrink-0 text-destructive" />
        <div>
          <h2 className="text-base font-semibold text-foreground">{title}</h2>
          <p className="mt-1 text-base leading-7 text-muted-foreground">{description}</p>
        </div>
      </div>
    </div>
  )
}
