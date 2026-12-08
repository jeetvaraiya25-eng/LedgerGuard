export function PageHeader({
  eyebrow,
  title,
  description,
}: {
  eyebrow?: string
  title: string
  description?: string
}) {
  return (
    <header className="space-y-2">
      {eyebrow ? (
        <p className="text-sm font-medium tracking-wide text-muted-foreground uppercase">{eyebrow}</p>
      ) : null}
      <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">{title}</h1>
      {description ? (
        <p className="max-w-3xl text-base leading-7 text-muted-foreground">{description}</p>
      ) : null}
    </header>
  )
}
