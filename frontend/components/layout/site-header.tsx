"use client"

import Link from "next/link"
import { ArrowUpRight, Menu } from "lucide-react"

import { Logo } from "@/components/brand/logo"
import { publicSections } from "@/components/layout/navigation"
import { interTight } from "@/components/landing/hero/font"
import { Sheet, SheetClose, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

export function SiteHeader() {
  const focus = "focus-visible:outline-[#0A0A0A]"

  return (
    <header
      data-tone={"light"}
      className={cn(
        "fixed inset-x-0 top-0 z-40 transition-[background-color,color,box-shadow] duration-300 ease-out",
        "bg-[#f6f7f7]/90 backdrop-blur-md text-[#0A0A0A] shadow-[0_1px_0_#16191910]",
      )}
    >
      <div className="mx-auto grid h-16 max-w-[1440px] grid-cols-[1fr_auto] items-center gap-3 px-5 max-[375px]:gap-1 max-[375px]:px-3 sm:px-8 min-[1120px]:grid-cols-[1fr_auto_1fr] lg:px-10">
        <Link
          href="#top"
          className={cn(
            "flex items-center gap-2 max-[375px]:gap-1 justify-self-start rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4",
            focus,
          )}
        >
          <Logo tone={"mono"} className="size-[1.375rem] shrink-0" />
          <span className="text-[1.0625rem] font-semibold tracking-[-0.03em]">LedgerGuard</span>
        </Link>

        <nav aria-label="Page sections" className="hidden items-center gap-5 min-[1120px]:flex xl:gap-8">
          {publicSections.map((section) => (
            <a
              key={section.href}
              href={section.href}
              className={cn(
                "rounded-sm text-[0.75rem] font-medium whitespace-nowrap tracking-[0.04em] uppercase transition-colors duration-200 focus-visible:outline-2 focus-visible:outline-offset-4",
                "text-[#1C1F1F] hover:text-[#6B6F6F]",
                focus,
              )}
            >
              {section.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center justify-end gap-2 max-[375px]:gap-1 justify-self-end">
          <Link
            href="/login"
            className={cn(
              "hidden h-10 items-center rounded-full px-4 whitespace-nowrap text-[0.8125rem] font-medium transition-colors duration-300 focus-visible:outline-2 focus-visible:outline-offset-2 sm:inline-flex",
              "text-[#3B3F3F] hover:text-[#0A0A0A]",
              focus,
            )}
          >
            Sign in
          </Link>
          <Link
            href="/signup"
            className={cn(
              "group inline-flex h-10 items-center gap-2.5 max-[375px]:gap-1 max-[375px]:pl-3 whitespace-nowrap rounded-full py-1 pr-1 pl-4 text-[0.8125rem] font-medium transition-colors duration-300 focus-visible:outline-2 focus-visible:outline-offset-2",
              "bg-[#0A0A0A] text-white",
              focus,
            )}
          >
            Get started
            <span
              aria-hidden="true"
              className={cn(
                "grid size-8 place-items-center rounded-full transition-[transform,background-color] duration-300 ease-out group-hover:rotate-45",
                "bg-white text-[#0A0A0A]",
              )}
            >
              <ArrowUpRight className="size-3.5" strokeWidth={2} />
            </span>
          </Link>
          <Sheet>
            <SheetTrigger
              render={
                <button
                  type="button"
                  aria-label="Open navigation"
                  className={cn(
                    "grid size-10 place-items-center rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 min-[1120px]:hidden",
                    "bg-[#0A0A0A]/[0.06] hover:bg-[#0A0A0A]/10",
                    focus,
                  )}
                >
                  <Menu aria-hidden="true" className="size-4" />
                </button>
              }
            />
            <SheetContent
              side="left"
              className={cn("lg-light w-80 overflow-y-auto border-[#E4E6E6] bg-[#FBFBFA] text-[#0A0A0A]", interTight.variable)}
              style={{ fontFamily: "var(--font-landing)" }}
            >
              <SheetHeader>
                <SheetTitle className="flex items-center gap-2 text-[#0A0A0A]">
                  <Logo tone="mono" className="size-6" />
                  <span className="font-semibold tracking-[-0.03em]">LedgerGuard</span>
                </SheetTitle>
              </SheetHeader>
              <nav aria-label="Mobile sections" className="flex flex-col px-4">
                {publicSections.map((section) => (
                  <SheetClose
                    key={section.href}
                    render={
                      <a
                        href={section.href}
                        className="rounded-lg px-3 py-3 text-[0.9375rem] font-medium tracking-[-0.01em] hover:bg-[#0A0A0A]/[0.05] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0A0A0A]"
                      >
                        {section.label}
                      </a>
                    }
                  />
                ))}
                <SheetClose
                  render={
                    <Link
                      href="/login"
                      className="rounded-lg px-3 py-3 text-[0.9375rem] font-medium hover:bg-[#0A0A0A]/[0.05] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0A0A0A]"
                    >
                      Sign in
                    </Link>
                  }
                />
                <SheetClose
                  render={
                    <Link
                      href="/signup"
                      className="mx-3 mt-3 inline-flex h-11 items-center justify-center rounded-full bg-[#0A0A0A] text-sm font-medium text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0A0A0A]"
                    >
                      Get started
                    </Link>
                  }
                />
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  )
}
