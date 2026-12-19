import type { ComponentProps } from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "inline-flex items-center gap-2 px-3 py-2 text-sm focus-visible:outline-2 disabled:opacity-50",
  { variants: { variant: { outline: "border", plain: "" } }, defaultVariants: { variant: "outline" } }
)

type Props = ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean }

export function Button({ asChild, className, variant, ...props }: Props) {
  const Component = asChild ? Slot : "button"
  return <Component data-slot="button" className={cn(buttonVariants({ variant }), className)} {...props} />
}
