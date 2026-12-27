import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertOctagon,
  ArrowUpRight,
  BarChart3,
  FileText,
  Layers,
  Map,
  MapPin,
  Sprout,
  TrendingUp,
} from 'lucide-react';

const PLATFORM_FEATURES = [
  {
    title: 'District Rainfall Intelligence',
    description: 'Daily and seasonal rainfall tracking paired with long-period climatological normals.',
    route: '/dashboard',
    Icon: MapPin,
    accent: '#32D9F0',
  },
  {
    title: 'Historical Rainfall Analytics',
    description: 'Multi-year precipitation trends, departure ratios, and IMD vs CHIRPS comparison.',
    route: '/dashboard/analytics',
    Icon: BarChart3,
    accent: '#437CFF',
  },
  {
    title: 'AI Anomaly Detection',
    description: 'Isolation Forest scoring isolating extreme rainfall spikes and extended dry periods.',
    route: '/dashboard/anomalies',
    Icon: AlertOctagon,
    accent: '#F59E0B',
  },
  {
    title: 'Interactive India Map',
    description: 'District-level spatial heatmap rendered on real geoBoundaries polygons.',
    route: '/dashboard/map',
    Icon: Map,
    accent: '#20D6A0',
  },
  {
    title: 'District Clustering & PCA',
    description: 'K-Means rainfall regimes and 100-mode spatial EOF pattern discovery.',
    route: '/dashboard/clusters',
    Icon: Layers,
    accent: '#32D9F0',
  },
  {
    title: 'Rainfall Prediction',
    description: 'XGBoost and Random Forest next-day and multi-day estimates with residual uncertainty.',
    route: '/dashboard/predictions',
    Icon: TrendingUp,
    accent: '#437CFF',
  },
  {
    title: 'Agricultural Insights',
    description: 'Kharif and Rabi moisture-stress indicators derived from consecutive dry-day streaks.',
    route: '/dashboard/agriculture',
    Icon: Sprout,
    accent: '#20D6A0',
  },
  {
    title: 'Climate Briefings',
    description: 'Exportable district and state climate reports backed by verified API telemetry.',
    route: '/dashboard/reports',
    Icon: FileText,
    accent: '#32D9F0',
  },
];

export function FeaturesSection() {
  return (
    <section id="intelligence" className="relative py-20 sm:py-24 border-t border-white/[0.06]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div className="max-w-2xl">
            <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#20D6A0]">
              Platform Capabilities
            </span>
            <h2 className="mt-2.5 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
              District-Scale Climate Intelligence
            </h2>
          </div>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-[#32D9F0] hover:underline"
          >
            Open Intelligence Suite
            <ArrowUpRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {PLATFORM_FEATURES.map((feature, idx) => {
            const { Icon } = feature;
            return (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 14 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.4, delay: idx * 0.04 }}
              >
                <Link
                  to={feature.route}
                  className="group ghost-card h-full rounded-xl p-5 flex flex-col justify-between block"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <div
                        className="flex h-10 w-10 items-center justify-center rounded-lg border"
                        style={{
                          borderColor: `${feature.accent}40`,
                          backgroundColor: `${feature.accent}15`,
                          color: feature.accent,
                        }}
                      >
                        <Icon className="h-4.5 w-4.5" />
                      </div>
                      <ArrowUpRight className="h-4 w-4 text-[#91A5BA] opacity-0 group-hover:opacity-100 group-hover:text-[#32D9F0] transition-all" />
                    </div>
                    <h3 className="mt-4 font-[var(--font-display)] text-base font-semibold text-[#F4F8FC] group-hover:text-[#32D9F0] transition-colors">
                      {feature.title}
                    </h3>
                    <p className="mt-2 text-xs leading-relaxed text-[#91A5BA]">
                      {feature.description}
                    </p>
                  </div>
                </Link>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
