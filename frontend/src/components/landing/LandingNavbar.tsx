import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, Menu, X } from 'lucide-react';
import { VarshaaiLogo } from '@/components/common/VarshaaiLogo';

const NAV_LINKS = [
  { label: 'Home', href: '#home' },
  { label: 'Intelligence', href: '#intelligence' },
  { label: 'Technology', href: '#technology' },
  { label: 'Data Sources', href: '#data-sources' },
  { label: 'About', href: '#about' },
];

export function LandingNavbar() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 28);
    };
    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  return (
    <header
      className={`fixed top-0 left-0 right-0 z-50 transition-all duration-300 ${
        scrolled ? 'glass-nav py-3 shadow-xl shadow-black/35' : 'bg-transparent py-5'
      }`}
    >
      {scrolled && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-[#32D9F0]/35 to-transparent" />
      )}
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <a href="#home" aria-label="VARSHAAI Home">
          <VarshaaiLogo size="md" />
        </a>

        {/* Desktop navigation */}
        <nav className="hidden md:flex items-center gap-7" aria-label="Primary Navigation">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-sm font-medium text-[#91A5BA] hover:text-[#F4F8FC] transition-colors"
            >
              {item.label}
            </a>
          ))}
        </nav>

        <div className="hidden md:flex items-center gap-3">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#32D9F0]/40 bg-[#32D9F0]/12 px-4 py-2 text-sm font-medium text-[#F4F8FC] hover:bg-[#32D9F0]/22 hover:border-[#32D9F0]/70 transition-all"
          >
            Launch Dashboard
            <ArrowUpRight className="h-4 w-4 text-[#32D9F0]" />
          </Link>
        </div>

        {/* Mobile menu button */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="md:hidden rounded-lg border border-white/10 bg-[#081626]/70 p-2 text-[#F4F8FC] cursor-pointer"
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="md:hidden glass-nav mt-2 mx-4 rounded-xl border border-white/10 p-4 space-y-2">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className="block rounded-lg px-3 py-2 text-sm font-medium text-[#91A5BA] hover:bg-white/5 hover:text-[#F4F8FC]"
            >
              {item.label}
            </a>
          ))}
          <Link
            to="/dashboard"
            onClick={() => setMobileOpen(false)}
            className="mt-2 flex items-center justify-center gap-1.5 rounded-lg border border-[#32D9F0]/40 bg-[#32D9F0]/15 px-4 py-2.5 text-sm font-medium text-[#F4F8FC]"
          >
            Launch Dashboard
            <ArrowUpRight className="h-4 w-4 text-[#32D9F0]" />
          </Link>
        </div>
      )}
    </header>
  );
}
