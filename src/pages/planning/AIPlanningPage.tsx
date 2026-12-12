import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { RouteComparison } from '../../components/planning/RouteComparison';
import { PortRecommendation } from '../../components/planning/PortRecommendation';
import { PartnerRecommendation } from '../../components/planning/PartnerRecommendation';
import { EmptyState } from '../../components/common/EmptyState';
import { LoadingState } from '../../components/common/LoadingState';
import { LogiMap } from '../../components/maps/LogiMap';
import { buildPlanningRouteMapData } from '../../data/mapLocations';
import { formatVolume, formatWeight } from '../../utils/formatters';
import { canEditPlanning } from '../../utils/permissions';

export const AIPlanningPage: React.FC = () => {
  const { user, shipments, aiPlans, regeneratePlan, inviteStakeholder } = useApp();
  const canEdit = canEditPlanning(user.role);
  const [searchParams, setSearchParams] = useSearchParams();

  const initialId = searchParams.get('shipment') ?? shipments[0]?.id ?? '';
  const [selectedShipmentId, setSelectedShipmentId] = useState(initialId);
  const [selectedRouteId, setSelectedRouteId] = useState<string | undefined>(undefined);
  const [isRefreshing, setIsRefreshing] = useState(false);

  useEffect(() => {
    const paramId = searchParams.get('shipment');
    if (paramId && paramId !== selectedShipmentId) {
      setSelectedShipmentId(paramId);
    }
  }, [searchParams, selectedShipmentId]);

  const shipment =
    shipments.find((s) => s.id === selectedShipmentId) ?? shipments[0];
  const plan = shipment ? aiPlans[shipment.id] : undefined;

  const handleRefresh = () => {
    if (!shipment) return;
    setIsRefreshing(true);
    setTimeout(() => {
      regeneratePlan(shipment.id);
      setIsRefreshing(false);
    }, 350);
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="AI Logistics Planning"
        title="Corridor, Port & Partner Analysis"
        description="Evaluate cargo constraints, port dwell indicators, transit trade-offs, and recommended logistics partners per shipment."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Select shipment for planning"
              value={shipment?.id ?? ''}
              onChange={(e) => {
                setSelectedShipmentId(e.target.value);
                setSelectedRouteId(undefined);
                setSearchParams({ shipment: e.target.value });
              }}
              className="rounded-sm border border-[#DDD8D0] bg-white px-3 py-2 text-xs font-medium text-[#1A1A1A] focus:border-[#1A1A1A] focus:outline-none"
            >
              {shipments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.reference} — {s.name}
                </option>
              ))}
            </select>
            {canEdit ? (
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
                {plan ? 'Recalculate Plan' : 'Generate Plan'}
              </button>
            ) : (
              <span className="border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs font-medium text-[#57534E]">
                Read-Only Approved Plan
              </span>
            )}
          </div>
        }
      />

      {isRefreshing ? (
        <LoadingState rows={5} label="Recalculating route & port intelligence..." />
      ) : !shipment ? (
        <EmptyState
          title="No shipments available"
          description="Create a shipment first to run logistics planning."
        />
      ) : !plan ? (
        <EmptyState
          title={`No plan generated yet for ${shipment.reference}`}
          description="Click Generate Plan above to evaluate ports, transit routes, and partner suitability for this consignment."
          action={
            <button
              type="button"
              onClick={handleRefresh}
              className="rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white"
            >
              Generate Plan Now
            </button>
          }
        />
      ) : (
        <div className="space-y-8">
          <div className="rounded-sm border border-[#F2CFC4] bg-[#F9EAE3]/60 px-4 py-2.5 text-xs text-[#7A2A12] flex flex-wrap items-center justify-between gap-2">
            <span>
              <strong>AI-Generated Planning Estimates:</strong> Transit durations, cost indices, reliability percentages, and port dwell times are rule-based / simulated planning benchmarks derived from shipment inputs ({shipment.originPort || shipment.originLocation} → {shipment.destinationPort || shipment.destinationLocation}) — not live carrier quotes or guaranteed vessel schedules.
            </span>
            <span className="rounded-sm bg-white border border-[#E5C2B7] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#9A3316]">
              Simulated Estimates
            </span>
          </div>

          {/* Planning Summary + Cargo Analysis Asymmetric Split */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <section className="xl:col-span-7 border border-[#DDD8D0] bg-white p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                    Planning Summary
                  </p>
                  <h2 className="mt-1 font-serif text-xl font-semibold text-[#1A1A1A]">
                    {plan.planningSummary.headline}
                  </h2>
                </div>
                <span className="text-[11px] text-[#77736D] tabular-nums">
                  Updated {plan.generatedAt}
                </span>
              </div>

              <p className="text-sm leading-relaxed text-[#57534E]">
                {plan.planningSummary.recommendedStrategy}
              </p>

              {plan.planningSummary.warnings.length > 0 && (
                <div className="border border-[#F3C8B2] bg-[#FDF4ED] p-4 space-y-1.5">
                  <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#9A3412]">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Operational Warnings
                  </p>
                  <ul className="space-y-1 text-xs text-[#9A3412]">
                    {plan.planningSummary.warnings.map((w) => (
                      <li key={w}>• {w}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="space-y-1.5 pt-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#77736D]">
                  Key Considerations
                </p>
                <ul className="space-y-1.5 text-xs text-[#57534E]">
                  {plan.planningSummary.considerations.map((c) => (
                    <li key={c} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#1E5631]" />
                      <span>{c}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </section>

            {/* Cargo Analysis */}
            <section className="xl:col-span-5 border border-[#DDD8D0] bg-white p-6 space-y-4">
              <div className="border-b border-[#DDD8D0] pb-3">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                  Cargo Analysis
                </p>
                <h2 className="mt-1 font-serif text-xl font-semibold text-[#1A1A1A]">
                  {shipment.reference} Load Profile
                </h2>
              </div>

              <p className="text-xs leading-relaxed text-[#57534E]">
                {plan.cargoAnalysis.summary}
              </p>

              <div className="grid grid-cols-2 gap-3 border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs">
                <div>
                  <span className="text-[#77736D]">Gross Weight</span>
                  <p className="mt-0.5 font-semibold tabular-nums text-[#1A1A1A]">
                    {formatWeight(shipment.weightKg)}
                  </p>
                </div>
                <div>
                  <span className="text-[#77736D]">Cubic Volume</span>
                  <p className="mt-0.5 font-semibold tabular-nums text-[#1A1A1A]">
                    {formatVolume(shipment.volumeCbm)}
                  </p>
                </div>
                <div className="col-span-2 border-t border-[#DDD8D0] pt-2">
                  <span className="text-[#77736D]">Equipment Recommendation</span>
                  <p className="mt-0.5 font-medium text-[#1A1A1A]">
                    {plan.cargoAnalysis.containerRecommendation}
                  </p>
                </div>
                <div className="col-span-2">
                  <span className="text-[#77736D]">Handling Classification</span>
                  <p className="mt-0.5 font-medium text-[#1A1A1A]">
                    {plan.cargoAnalysis.handlingClassification}
                  </p>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-[#77736D] mb-1.5">
                  Planning Considerations
                </p>
                <ul className="space-y-1 text-xs text-[#57534E]">
                  {plan.cargoAnalysis.planningConsiderations.map((item) => (
                    <li key={item}>• {item}</li>
                  ))}
                </ul>
              </div>
            </section>
          </div>

          {/* Route Recommendations */}
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Route Recommendations ({shipment.originPort || shipment.originLocation} → {shipment.destinationPort || shipment.destinationLocation})
              </h2>
              <span className="text-[11px] font-medium text-[#77736D]">
                Estimated benchmarks · Not live carrier quotes
              </span>
            </div>
            {(() => {
              const routeMap = buildPlanningRouteMapData(shipment, plan, selectedRouteId);
              const activeRoute =
                plan.routes.find((r) => r.id === selectedRouteId) ??
                plan.routes.find((r) => r.recommended) ??
                plan.routes[0];
              return (
                <LogiMap
                  title="Logistics Route Map"
                  subtitle="Click any corridor line on the map or a route row below to highlight alternative transshipment paths."
                  badgeText={
                    activeRoute
                      ? `Selected: ${activeRoute.name} (${activeRoute.transitDays}d · ${activeRoute.estimatedCostIndex})`
                      : undefined
                  }
                  markers={routeMap.markers}
                  paths={routeMap.paths}
                  heightClass="h-[320px]"
                  onSelectRoute={(routeId) => setSelectedRouteId(routeId)}
                  footerRight="Simulated corridor planning preview"
                />
              );
            })()}
            <RouteComparison
              routes={plan.routes}
              selectedRouteId={selectedRouteId}
              onSelectRoute={setSelectedRouteId}
            />
          </section>

          {/* Port Recommendations */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Port Recommendations & Dwell Benchmarks
            </h2>
            <PortRecommendation ports={plan.ports} />
          </section>

          {/* Partner Recommendations */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Recommended Logistics Partners
            </h2>
            <PartnerRecommendation
              partners={plan.partners}
              onInvitePartner={
                canEdit
                  ? (partner) => {
                      inviteStakeholder({
                        shipmentId: shipment.id,
                        name: `${partner.company.split(' ')[0]} Desk`,
                        company: partner.company,
                        role: partner.role,
                        email: `ops@${partner.company.toLowerCase().replace(/[^a-z]/g, '').slice(0, 14)}.com`,
                        phone: '+49 40 8900 100',
                        responsibilities: partner.rationale,
                      });
                    }
                  : undefined
              }
            />
          </section>
        </div>
      )}
    </div>
  );
};
