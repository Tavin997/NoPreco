// Ícones simples, desenhados em SVG. Usam a cor do texto em volta (currentColor), então a cor
// de cada um vem do CSS. São decorativos: aria-hidden os esconde dos leitores de tela.
import type { SVGProps } from 'react'

function Icon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    />
  )
}

export function CheckIcon() {
  return (
    <Icon>
      <circle cx="12" cy="12" r="9" />
      <path d="m8.5 12.5 2.5 2.5 4.5-5" />
    </Icon>
  )
}

export function LockIcon() {
  return (
    <Icon>
      <rect x="5" y="11" width="14" height="9" rx="2" />
      <path d="M8 11V8a4 4 0 0 1 8 0v3" />
    </Icon>
  )
}

export function MailIcon() {
  return (
    <Icon>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3.5 6.5 8.5 6.5 8.5-6.5" />
    </Icon>
  )
}

export function AlertIcon() {
  return (
    <Icon>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7.5v5.5" />
      <path d="M12 16.5h.01" />
    </Icon>
  )
}

export function TagIcon() {
  return (
    <Icon>
      <path d="M3 3h8.5l9.1 9.1a1.9 1.9 0 0 1 0 2.7l-5.8 5.8a1.9 1.9 0 0 1-2.7 0L3 11.5Z" />
      <circle cx="7.5" cy="7.5" r="1.5" />
    </Icon>
  )
}
