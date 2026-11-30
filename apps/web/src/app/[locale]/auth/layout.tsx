export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    // The auth screens are one column of 384px (max-w-sm), centred on the page. The
    // measure is the card's, so the layout only centres and pads.
    <div className="flex min-h-[calc(100vh-var(--topbar-h))] w-full items-start justify-center bg-background px-6 py-14">
      <div className="w-full max-w-sm">{children}</div>
    </div>
  );
}
