import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { VarshaaiLogo } from '@/components/common/VarshaaiLogo';

export function CtaAndFooter() {
  return (
    <>
      {/* Final CTA with Fluttering Ghost Gradient Backdrop */}
      <section className="relative py-20 sm:py-28 border-t border-white/[0.06] overflow-hidden">
        <div
          className="pointer-events-none absolute -inset-16 ghost-aurora-ribbon blur-3xl"
          style={{
            background:
              'radial-gradient(45% 55% at 35% 50%, rgba(50,217,240,0.16) 0%, transparent 65%), radial-gradient(45% 55% at 68% 45%, rgba(32,214,160,0.14) 0%, transparent 65%), radial-gradient(50% 60% at 50% 60%, rgba(67,124,255,0.14) 0%, transparent 70%)',
          }}
        />
        <div className="relative mx-auto max-w-4xl px-4 sm:px-6 text-center">
          <h2 className="font-[var(--font-display)] text-3xl sm:text-5xl font-semibold tracking-tight text-[#F4F8FC]">
            Explore the Intelligence Behind India&apos;s Rainfall.
          </h2>
          <p className="mt-4 text-sm sm:text-base text-[#91A5BA] max-w-2xl mx-auto">
            Enter the VARSHAAI workspace to inspect district-level rainfall analytics, anomaly
            monitoring, clustering regimes, and predictive intelligence.
          </p>
          <div className="mt-8">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#32D9F0] via-[#437CFF] to-[#20D6A0] px-7 py-3.5 text-sm font-semibold text-[#050914] shadow-[0_0_32px_-8px_rgba(50,217,240,0.65)] hover:brightness-110 transition-all"
            >
              Launch VARSHAAI Dashboard
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/[0.08] bg-[#040711] py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-10">
            <div className="space-y-4">
              <VarshaaiLogo size="md" showTagline />
              <p className="text-xs text-[#91A5BA] leading-relaxed">
                India&apos;s AI-Powered Rainfall Intelligence &amp; Climate Risk Platform.
                Transforming historical precipitation observations into transparent, district-level
                climate intelligence.
              </p>
            </div>

            <div>
              <h4 className="font-[var(--font-display)] text-xs font-semibold uppercase tracking-[0.14em] text-[#F4F8FC]">
                Platform &amp; Technology
              </h4>
              <ul className="mt-4 space-y-2.5 text-xs text-[#91A5BA]">
                <li>
                  <a href="#intelligence" className="hover:text-[#32D9F0] transition-colors">
                    District Intelligence
                  </a>
                </li>
                <li>
                  <a href="#technology" className="hover:text-[#32D9F0] transition-colors">
                    ML Pipeline (IF, K-Means, RF, XGBoost, PCA)
                  </a>
                </li>
                <li>
                  <Link to="/dashboard/models" className="hover:text-[#32D9F0] transition-colors">
                    Model Registry
                  </Link>
                </li>
                <li>
                  <Link to="/dashboard" className="hover:text-[#32D9F0] transition-colors">
                    Dashboard Shell
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-[var(--font-display)] text-xs font-semibold uppercase tracking-[0.14em] text-[#F4F8FC]">
                Data Sources &amp; SDG
              </h4>
              <ul className="mt-4 space-y-2.5 text-xs text-[#91A5BA]">
                <li>
                  <a href="#data-sources" className="hover:text-[#32D9F0] transition-colors">
                    IMD Gridded Rainfall (Available)
                  </a>
                </li>
                <li>
                  <a href="#data-sources" className="hover:text-[#32D9F0] transition-colors">
                    District Boundaries (Available)
                  </a>
                </li>
                <li>
                  <a href="#data-sources" className="hover:text-[#32D9F0] transition-colors">
                    CHIRPS &amp; ERA5-Land (Planned)
                  </a>
                </li>
                <li>
                  <a href="#about" className="hover:text-[#32D9F0] transition-colors">
                    SDG 13 · SDG 2 · SDG 11 Alignment
                  </a>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-[var(--font-display)] text-xs font-semibold uppercase tracking-[0.14em] text-[#F4F8FC]">
                Data Limitations &amp; Project Info
              </h4>
              <p className="mt-4 text-xs text-[#91A5BA] leading-relaxed">
                Gridded rainfall products interpolate station networks and may smooth localized
                orographic cloudbursts. Forecasts represent probabilistic guidance rather than
                official statutory weather warnings.
              </p>
              <p className="mt-3 font-mono text-[11px] text-[#91A5BA]/80">
                VARSHAAI · Phase 01 Frontend Architecture
              </p>
            </div>
          </div>

          <div className="mt-12 pt-6 border-t border-white/[0.06] flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#91A5BA]">
            <span>© {new Date().getFullYear()} VARSHAAI Climate Intelligence Platform.</span>
            <span className="font-mono text-[11px] text-center sm:text-right">
              Earth 3D Model: &ldquo;Earth&rdquo; by Akshat (CC-BY-4.0) · React · Three.js · GLSL
            </span>
          </div>
        </div>
      </footer>
    </>
  );
}
