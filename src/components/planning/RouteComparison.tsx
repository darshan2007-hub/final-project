import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowRight, CheckCircle2 } from 'lucide-react';
import { RouteOption } from '../../types';

interface RouteComparisonProps {
  routes: RouteOption[];
  selectedRouteId?: string;
  onSelectRoute?: (routeId: string) => void;
}

export const RouteComparison: React.FC<RouteComparisonProps> = ({
  routes,
  selectedRouteId,
  onSelectRoute,
}) => {
  const activeRoute =
    routes.find((r) => r.id === selectedRouteId) ??
    routes.find((r) => r.recommended) ??
    routes[0];

  const chartData = routes.map((r) => ({
    name: r.name.split('(')[0].trim().slice(0, 22),
    transitDays: r.transitDays,
    reliability: r.reliabilityScore,
  }));

  return (
    <div className="space-y-6">
      {/* Editorial Corridor Schematic */}
      {activeRoute && (
        <div className="border border-[#DDD8D0] bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DDD8D0] pb-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                Corridor Schematic · {activeRoute.mode}
              </p>
              <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                {activeRoute.name}
              </h3>
            </div>
            <div className="flex flex-wrap items-center gap-4 text-xs tabular-nums">
              <span>
                Est. Transit (Sim.): <strong className="text-[#1A1A1A]">{activeRoute.transitDays} days</strong>
              </span>
              <span>
                Est. Reliability (Sim.): <strong className="text-[#1E5631]">{activeRoute.reliabilityScore}%</strong>
              </span>
            </div>
          </div>

          <div className="mt-5 overflow-x-auto pb-2">
            <div className="flex min-w-[540px] items-center justify-between gap-2 px-2">
              {activeRoute.waypoints.map((wp, idx) => (
                <React.Fragment key={wp + idx}>
                  <div className="flex flex-col items-center text-center min-w-[90px]">
                    <div
                      className={`flex h-7 w-7 items-center justify-center border text-xs font-semibold ${
                        idx === 0 || idx === activeRoute.waypoints.length - 1
                          ? 'border-[#D94E28] bg-[#D94E28] text-white'
                          : 'border-[#1A1A1A] bg-[#FAF8F5] text-[#1A1A1A]'
                      }`}
                    >
                      {idx + 1}
                    </div>
                    <span className="mt-2 text-xs font-medium text-[#1A1A1A] leading-tight">
                      {wp}
                    </span>
                    <span className="mt-0.5 text-[10px] text-[#77736D]">
                      {idx === 0
                        ? 'Origin'
                        : idx === activeRoute.waypoints.length - 1
                          ? 'Final Delivery'
                          : 'Waypoint'}
                    </span>
                  </div>
                  {idx < activeRoute.waypoints.length - 1 && (
                    <div className="flex-1 flex items-center">
                      <div className="h-[1px] w-full bg-[#1A1A1A]/30" />
                      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#D94E28]" />
                    </div>
                  )}
                </React.Fragment>
              ))}
            </div>
          </div>
          <p className="mt-4 border-t border-[#F0EDE7] pt-3 text-xs text-[#57534E]">
            {activeRoute.highlights}
          </p>
        </div>
      )}

      {/* Structured Comparison Table + Transit Chart */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8 overflow-x-auto border border-[#DDD8D0] bg-white">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#DDD8D0] bg-[#F0EDE7]/70 text-[11px] font-semibold uppercase tracking-wider text-[#77736D]">
                <th className="px-4 py-3">Route Option</th>
                <th className="px-4 py-3 whitespace-nowrap">Mode</th>
                <th className="px-4 py-3 whitespace-nowrap">Est. Transit</th>
                <th className="px-4 py-3 whitespace-nowrap">Stops</th>
                <th className="px-4 py-3 whitespace-nowrap">Est. Cost (Sim.)</th>
                <th className="px-4 py-3 whitespace-nowrap">Est. Reliability</th>
                <th className="px-4 py-3 text-right whitespace-nowrap">Select</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDD8D0]">
              {routes.map((route) => {
                const isSelected = activeRoute?.id === route.id;
                return (
                  <tr
                    key={route.id}
                    className={isSelected ? 'bg-[#FAF8F5]' : 'hover:bg-[#FAF8F5]/60'}
                  >
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-[#1A1A1A]">{route.name}</span>
                        {route.recommended && (
                          <span className="border border-[#D94E28]/35 bg-[#D94E28]/10 px-1.5 py-0.5 text-[10px] font-semibold text-[#B43817]">
                            Recommended
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-[#77736D]">{route.corridor}</p>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-[#1A1A1A]">{route.mode}</td>
                    <td className="px-4 py-3.5 text-xs font-medium tabular-nums text-[#1A1A1A]">
                      {route.transitDays} days
                    </td>
                    <td className="px-4 py-3.5 text-xs tabular-nums text-[#57534E]">
                      {route.transshipmentStops}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-medium tabular-nums text-[#1A1A1A]">
                      {route.estimatedCostIndex}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-semibold tabular-nums text-[#1E5631]">
                      {route.reliabilityScore}%
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectRoute?.(route.id)}
                        className={`inline-flex items-center gap-1 rounded-sm border px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors ${
                          isSelected
                            ? 'border-[#1A1A1A] bg-[#1A1A1A] text-white'
                            : 'border-[#DDD8D0] bg-white text-[#1A1A1A] hover:bg-[#F0EDE7]'
                        }`}
                      >
                        {isSelected && <CheckCircle2 className="h-3 w-3 shrink-0" />}
                        {isSelected ? 'Selected' : 'Select Route'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <div className="xl:col-span-4 border border-[#DDD8D0] bg-white p-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Est. Transit Days vs. Reliability % (Simulated)
          </p>
          <div className="mt-3 h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8E3DB" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#77736D' }} interval={0} />
                <YAxis width={34} tick={{ fontSize: 10, fill: '#77736D' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FAF8F5',
                    borderColor: '#DDD8D0',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="transitDays" name="Est. Transit (Days)" fill="#D94E28" />
                <Bar dataKey="reliability" name="Est. Reliability (%)" fill="#1A1A1A" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
