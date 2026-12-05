import type { ReactNode } from 'react'

function Icon({ children, size = 18 }: { children: ReactNode; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  )
}

export const ShieldIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M12 2.5 4.5 5.5v6c0 4.6 3.1 8.4 7.5 10 4.4-1.6 7.5-5.4 7.5-10v-6L12 2.5Z" />
    <path d="m9 12 2 2 4-4" />
  </Icon>
)

export const SearchIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <circle cx="10.5" cy="10.5" r="6.5" />
    <path d="m15.5 15.5 5 5" />
  </Icon>
)

export const CodeIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="m9 7-5 5 5 5M15 7l5 5-5 5" />
  </Icon>
)

export const ScanIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3" />
    <path d="M7 12h10" />
  </Icon>
)

export const UserIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <circle cx="12" cy="8" r="3.5" />
    <path d="M5 20c.6-3.5 3.2-5.5 7-5.5s6.4 2 7 5.5" />
  </Icon>
)

export const DownloadIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M12 3v12m0 0 4-4m-4 4-4-4" />
    <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
  </Icon>
)

export const CheckIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="m5 12 4.5 4.5L19 7" />
  </Icon>
)

export const WarningIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M12 3 2.5 20h19L12 3Z" />
    <path d="M12 9v5m0 3h.01" />
  </Icon>
)

export const LayersIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="m12 3 9 5-9 5-9-5 9-5Z" />
    <path d="m3 12 9 5 9-5" />
    <path d="m3 16 9 5 9-5" />
  </Icon>
)

export const FilterIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M3 5h18l-7 8v6l-4 2v-8L3 5Z" />
  </Icon>
)

export const ArrowIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M4 12h15m0 0-5-5m5 5-5 5" />
  </Icon>
)

export const PlusIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M12 5v14M5 12h14" />
  </Icon>
)

export const ChartIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M5 19V9m7 10V5m7 14v-7" />
  </Icon>
)

export const GithubIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M9 19c-4 1.2-4-2-6-2.5m12 5v-3.4a3 3 0 0 0-.8-2.3c2.6-.3 5.3-1.3 5.3-5.8A4.5 4.5 0 0 0 18.3 5 4.2 4.2 0 0 0 18.2 2S17.1 1.7 15 3a12 12 0 0 0-6 0C6.9 1.7 5.8 2 5.8 2A4.2 4.2 0 0 0 5.7 5a4.5 4.5 0 0 0-1.2 3.2c0 4.4 2.7 5.5 5.3 5.8a3 3 0 0 0-.8 2.3V22" />
  </Icon>
)

export const ChatIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="M4 5h16v11H9l-5 4V5Z" />
    <path d="M9 9h.01M15 9h.01" />
  </Icon>
)

export const SendIcon = ({ size }: { size?: number }) => (
  <Icon size={size}>
    <path d="m21 3-9 18-2.5-7.5L2 11l19-8Z" />
    <path d="m9.5 13.5 5-5" />
  </Icon>
)
