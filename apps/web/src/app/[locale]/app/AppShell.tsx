export default function AppShell({
  children,
}: {
  locale: string;
  children: React.ReactNode;
}) {
  return (
    <div className="app-shell mx-auto min-h-screen w-full max-w-7xl px-page py-5 max-[240px]:px-2 max-[240px]:py-2 sm:py-7">
      {children}
    </div>
  );
}
