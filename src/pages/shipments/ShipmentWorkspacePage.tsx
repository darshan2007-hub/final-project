import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Plus, RefreshCw, Truck, UserPlus } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { ShipmentHeader } from '../../components/shipments/ShipmentHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { DocumentChecklist } from '../../components/documents/DocumentChecklist';
import { SimplifiedDocumentCenter } from '../../components/documents/SimplifiedDocumentCenter';
import { TaskTable } from '../../components/tasks/TaskTable';
import { TaskForm } from '../../components/tasks/TaskForm';
import { StakeholderList } from '../../components/collaboration/StakeholderList';
import { InvitationDialog } from '../../components/collaboration/InvitationDialog';
import { ActivityTimeline } from '../../components/timeline/ActivityTimeline';
import { RouteComparison } from '../../components/planning/RouteComparison';
import { PortRecommendation } from '../../components/planning/PortRecommendation';
import { EmptyState } from '../../components/common/EmptyState';
import { ShipmentEcosystemPanel } from '../../components/ecosystem/ShipmentEcosystemPanel';
import { LogiMap } from '../../components/maps/LogiMap';
import { buildShipmentJourneyMapData } from '../../data/mapLocations';
import { LogisticsTask } from '../../types';
import { formatShortDate, formatVolume, formatWeight } from '../../utils/formatters';
import {
  canAccessPlanning,
  canEditPlanning,
  canInviteStakeholders,
  canManageTasks,
  getAllowedShipmentStatuses,
} from '../../utils/permissions';

type WorkspaceTab =
  | 'overview'
  | 'planning'
  | 'documents'
  | 'tasks'
  | 'collaboration'
  | 'timeline';

const TABS: { key: WorkspaceTab; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'planning', label: 'AI Planning' },
  { key: 'documents', label: 'Documents' },
  { key: 'tasks', label: 'Tasks' },
  { key: 'collaboration', label: 'Collaboration' },
  { key: 'timeline', label: 'Activity Timeline' },
];

export const ShipmentWorkspacePage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const {
    user,
    shipments,
    updateShipmentStatus,
    stakeholders,
    inviteStakeholder,
    respondToInvitation,
    documents,
    checklists,
    tasks,
    createTask,
    updateTask,
    updateTaskStatus,
    activities,
    aiPlans,
    regeneratePlan,
    backendStatus,
    coordinationPhase,
    syncShipmentWithAgents,
    ecosystemOverview,
    refreshEcosystem,
  } = useApp();

  const [activeTab, setActiveTab] = useState<WorkspaceTab>('overview');
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<LogisticsTask | null>(null);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [selectedRouteId, setSelectedRouteId] = useState<string | undefined>(undefined);

  const shipment =
    shipments.find((s) => s.id === id || s.reference === id) ?? shipments[0];
  const visibleVehicle = (ecosystemOverview?.vehicles ?? []).find(
    (v) => v.shipment_id === shipment?.reference
  );

  if (!shipment) {
    return (
      <EmptyState
        title="Shipment not found"
        description="The requested shipment workspace could not be located."
        action={
          <Link
            to="/shipments"
            className="rounded-sm bg-[#1A1A1A] px-4 py-2 text-xs font-medium text-white"
          >
            Return to All Shipments
          </Link>
        }
      />
    );
  }

  const canPlan = canAccessPlanning(user.role);
  const canModifyPlan = canEditPlanning(user.role);
  const canInvite = canInviteStakeholders(user.role);
  const canEditTasks = canManageTasks(user.role);
  const visibleTabs = TABS.filter((tab) => (tab.key === 'planning' ? canPlan : true));

  const shpStakeholders = stakeholders.filter((s) => s.shipmentId === shipment.id);
  const shpDocs = documents.filter((d) => d.shipmentId === shipment.id);
  const shpChecklist = checklists.filter((c) => c.shipmentId === shipment.id);
  const shpTasks = tasks.filter((t) => t.shipmentId === shipment.id);
  const shpActivities = activities.filter((a) => a.shipmentId === shipment.id);
  const plan = aiPlans[shipment.id];

  const completedTasksCount = shpTasks.filter((t) => t.status === 'Completed').length;
  const verifiedDocsCount = shpDocs.filter(
    (d) => d.reviewStatus === 'Approved' || d.reviewStatus === 'Validated'
  ).length;

  return (
    <div className="space-y-6">
      <ShipmentHeader
        shipment={shipment}
        stakeholders={shpStakeholders}
        onStatusChange={(st) => updateShipmentStatus(shipment.id, st)}
        statusOptions={getAllowedShipmentStatuses(user.role)}
        canOpenPlanning={canModifyPlan}
      />

      {visibleVehicle && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-sm border border-[#F2CFC4] bg-[#F9EAE3] px-4 py-2.5 text-xs text-[#9A3316]">
          <div className="flex items-center gap-2">
            <Truck className="h-4 w-4 shrink-0" />
            <span>
              Vehicle Assigned:{' '}
              <strong className="font-mono">{visibleVehicle.vehicle_number}</strong> ({visibleVehicle.vehicle_type}) ·{' '}
              {visibleVehicle.current_status.replace(/_/g, ' ').toUpperCase()} · {visibleVehicle.last_known_location}
            </span>
          </div>
          <Link
            to={`/tracking/vehicle/${encodeURIComponent(visibleVehicle.vehicle_number)}`}
            className="font-semibold text-[#D94E28] hover:underline"
          >
            Track Vehicle {visibleVehicle.vehicle_number} →
          </Link>
        </div>
      )}

      {/* Workspace Tabs + Multi-Agent Sync */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DDD8D0] bg-[#FAF8F5]">
        <div className="overflow-x-auto">
          <div className="flex min-w-max items-center gap-6">
          {visibleTabs.map((tab) => {
            const isActive = activeTab === tab.key;
            const badge =
              tab.key === 'documents'
                ? shpDocs.length
                : tab.key === 'tasks'
                  ? shpTasks.length
                  : tab.key === 'collaboration'
                    ? shpStakeholders.length
                    : undefined;

            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveTab(tab.key)}
                className={`relative py-3 text-sm transition-colors ${
                  isActive
                    ? 'font-medium text-[#1A1A1A]'
                    : 'text-[#77736D] hover:text-[#1A1A1A]'
                }`}
              >
                <span>{tab.label}</span>
                {typeof badge === 'number' && (
                  <span className="ml-1.5 bg-[#F0EDE7] px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-[#1A1A1A]">
                    {badge}
                  </span>
                )}
                {isActive && (
                  <motion.span
                    layoutId="shipment-workspace-tab"
                    transition={{ type: 'spring', stiffness: 450, damping: 34 }}
                    className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#D94E28]"
                  />
                )}
              </button>
            );
          })}
          </div>
        </div>

        <button
          type="button"
          disabled={Boolean(coordinationPhase)}
          onClick={() => syncShipmentWithAgents(shipment.id)}
          className="mb-1 inline-flex items-center gap-1.5 border border-[#DDD8D0] bg-white px-3 py-1.5 text-xs font-medium text-[#1A1A1A] hover:border-[#1A1A1A] disabled:opacity-60 transition-colors"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-[#D94E28] ${coordinationPhase ? 'animate-spin' : ''}`} />
          <span>{coordinationPhase ?? (backendStatus.connected ? 'Run 5-Agent Sync' : 'Sync Agents')}</span>
        </button>
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <div className="xl:col-span-8 space-y-6">
            {/* Shipment & Cargo Summary */}
            <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
              <div className="border-b border-[#DDD8D0] pb-3">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                  Consignment Summary
                </p>
                <h2 className="mt-1 font-serif text-xl font-semibold text-[#1A1A1A]">
                  Cargo & Route Particulars
                </h2>
              </div>

              <p className="text-sm leading-relaxed text-[#57534E]">
                {shipment.cargoDescription}
              </p>

              <div className="grid grid-cols-1 gap-6 pt-2 md:grid-cols-2">
                <div className="space-y-2 border border-[#DDD8D0] bg-[#FAF8F5] p-4 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-[#77736D]">
                    Cargo Information
                  </p>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Category</span>
                    <span className="font-medium text-[#1A1A1A]">{shipment.cargoCategory}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Quantity</span>
                    <span className="font-medium text-[#1A1A1A]">{shipment.quantity}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Weight / Volume</span>
                    <span className="font-medium tabular-nums text-[#1A1A1A]">
                      {formatWeight(shipment.weightKg)} / {formatVolume(shipment.volumeCbm)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Packaging</span>
                    <span className="font-medium text-[#1A1A1A]">{shipment.packagingType}</span>
                  </div>
                </div>

                <div className="space-y-2 border border-[#DDD8D0] bg-[#FAF8F5] p-4 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-[#77736D]">
                    Route Information
                  </p>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Origin</span>
                    <span className="font-medium text-[#1A1A1A]">
                      {shipment.originLocation}, {shipment.originCountry}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Destination</span>
                    <span className="font-medium text-[#1A1A1A]">
                      {shipment.destinationLocation}, {shipment.destinationCountry}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Port Pair</span>
                    <span className="font-medium text-[#1A1A1A]">
                      {shipment.originPort} → {shipment.destinationPort}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#77736D]">Schedule</span>
                    <span className="font-medium tabular-nums text-[#1A1A1A]">
                      {formatShortDate(shipment.expectedDeparture)} →{' '}
                      {formatShortDate(shipment.expectedArrival)}
                    </span>
                  </div>
                </div>
              </div>

              {(shipment.specialInstructions || shipment.notes) && (
                <div className="border-t border-[#DDD8D0] pt-4 text-xs space-y-1.5">
                  <p className="font-semibold text-[#1A1A1A]">Handling Instructions & Notes</p>
                  <p className="text-[#57534E]">{shipment.specialInstructions}</p>
                  {shipment.notes && <p className="text-[#77736D]">{shipment.notes}</p>}
                </div>
              )}
            </section>

            {/* Shipment Journey Map */}
            {(() => {
              const journeyMap = buildShipmentJourneyMapData(shipment);
              return (
                <LogiMap
                  title={`Shipment Journey Map — ${shipment.reference}`}
                  subtitle={`${shipment.originLocation} → ${shipment.originPort} → ${shipment.destinationPort} → ${shipment.destinationLocation}`}
                  badgeText={`Milestone Progress: ${journeyMap.progressPercent}%`}
                  markers={journeyMap.markers}
                  paths={journeyMap.paths}
                  heightClass="h-[290px]"
                  footerRight={`ETA: ${formatShortDate(shipment.expectedArrival)}`}
                />
              );
            })()}

            {/* Recent Activities */}
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Recent Shipment Activities
                </h3>
                <button
                  type="button"
                  onClick={() => setActiveTab('timeline')}
                  className="text-xs font-medium text-[#D94E28] hover:underline"
                >
                  View full timeline
                </button>
              </div>
              {shpActivities.length > 0 ? (
                <ActivityTimeline events={shpActivities.slice(0, 4)} showShipmentRef={false} />
              ) : (
                <EmptyState
                  title="No recorded activities yet"
                  description="Actions taken in Documents, Tasks, or Collaboration appear here."
                />
              )}
            </section>
          </div>

          {/* Right Rail: Document Progress, Task Progress, Stakeholder Overview */}
          <div className="xl:col-span-4 space-y-6">
            <section className="border border-[#DDD8D0] bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Document Progress
                </h3>
                <button
                  type="button"
                  onClick={() => setActiveTab('documents')}
                  className="text-xs font-medium text-[#D94E28] hover:underline"
                >
                  Open Docs
                </button>
              </div>
              <p className="text-xs text-[#77736D]">
                {verifiedDocsCount} of {shpDocs.length} uploaded document(s) validated or approved.
              </p>
              <div className="h-2 w-full bg-[#F0EDE7]">
                <div
                  className="h-2 bg-[#1E5631] transition-all"
                  style={{
                    width: `${
                      shpDocs.length > 0
                        ? Math.round((verifiedDocsCount / shpDocs.length) * 100)
                        : 0
                    }%`,
                  }}
                />
              </div>
              <div className="divide-y divide-[#DDD8D0] pt-2">
                {shpDocs.map((d) => (
                  <Link
                    key={d.id}
                    to={`/documents/${d.id}`}
                    className="flex items-center justify-between py-2 text-xs hover:text-[#D94E28]"
                  >
                    <span className="truncate pr-2 font-medium">{d.type}</span>
                    <StatusBadge status={d.reviewStatus} />
                  </Link>
                ))}
              </div>
            </section>

            <section className="border border-[#DDD8D0] bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Task Progress
                </h3>
                <button
                  type="button"
                  onClick={() => setActiveTab('tasks')}
                  className="text-xs font-medium text-[#D94E28] hover:underline"
                >
                  Open Tasks
                </button>
              </div>
              <p className="text-xs text-[#77736D]">
                {completedTasksCount} of {shpTasks.length} shipment task(s) completed.
              </p>
              <div className="h-2 w-full bg-[#F0EDE7]">
                <div
                  className="h-2 bg-[#D94E28] transition-all"
                  style={{
                    width: `${
                      shpTasks.length > 0
                        ? Math.round((completedTasksCount / shpTasks.length) * 100)
                        : 0
                    }%`,
                  }}
                />
              </div>
              <div className="divide-y divide-[#DDD8D0] pt-2">
                {shpTasks.slice(0, 3).map((t) => (
                  <div key={t.id} className="py-2 text-xs flex items-center justify-between gap-2">
                    <span className="truncate font-medium text-[#1A1A1A]">{t.title}</span>
                    <StatusBadge status={t.status} />
                  </div>
                ))}
              </div>
            </section>

            <section className="border border-[#DDD8D0] bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Stakeholder Overview
                </h3>
                {canInvite && (
                  <button
                    type="button"
                    onClick={() => setInviteOpen(true)}
                    className="text-xs font-medium text-[#D94E28] hover:underline"
                  >
                    + Invite
                  </button>
                )}
              </div>
              <div className="divide-y divide-[#DDD8D0]">
                {shpStakeholders.map((stk) => (
                  <div
                    key={stk.id}
                    className="flex items-center justify-between gap-2 py-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-[#1A1A1A] truncate">{stk.company}</p>
                      <p className="text-[11px] text-[#77736D]">{stk.name}</p>
                    </div>
                    <StatusBadge status={stk.invitationStatus} />
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}

      {activeTab === 'planning' && canPlan && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border border-[#DDD8D0] bg-white p-5">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#77736D]">
                AI Corridor Analysis
              </p>
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                {plan ? plan.planningSummary.headline : `Generate Logistics Plan for ${shipment.reference}`}
              </h2>
            </div>
            <div className="flex items-center gap-2.5">
              {canModifyPlan ? (
                <>
                  <button
                    type="button"
                    onClick={() => regeneratePlan(shipment.id)}
                    className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    {plan ? 'Refresh Plan' : 'Generate Plan'}
                  </button>
                  <Link
                    to={`/planning?shipment=${shipment.id}`}
                    className="rounded-sm border border-[#1A1A1A] bg-white px-4 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white transition-colors"
                  >
                    Full Planning Workspace
                  </Link>
                </>
              ) : (
                <span className="border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs font-medium text-[#57534E]">
                  Read-Only Approved Plan
                </span>
              )}
            </div>
          </div>

          {plan ? (
            <>
              <RouteComparison
                routes={plan.routes}
                selectedRouteId={selectedRouteId}
                onSelectRoute={setSelectedRouteId}
              />
              <PortRecommendation ports={plan.ports} />
            </>
          ) : (
            <EmptyState
              title="No logistics plan generated yet"
              description="Generate port, route, and carrier recommendations based on this shipment's cargo specs."
            />
          )}
        </div>
      )}

      {activeTab === 'documents' && (
        <div className="space-y-6">
          <SimplifiedDocumentCenter
            shipments={shipments}
            documents={ecosystemOverview?.documents ?? []}
            fixedShipmentId={shipment.reference || shipment.id}
            onRefresh={refreshEcosystem}
          />

          <div className="space-y-3">
            <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Required Document Checklist
            </h3>
            {shpChecklist.length > 0 ? (
              <DocumentChecklist items={shpChecklist} />
            ) : (
              <EmptyState
                title="No checklist items"
                description="Checklist items will populate as documents are mapped."
              />
            )}
          </div>
        </div>
      )}

      {activeTab === 'tasks' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Shipment Tasks ({shpTasks.length})
            </h3>
            {canEditTasks && (
              <button
                type="button"
                onClick={() => {
                  setEditingTask(null);
                  setTaskModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Task
              </button>
            )}
          </div>

          {shpTasks.length > 0 ? (
            <TaskTable
              tasks={shpTasks}
              onStatusChange={updateTaskStatus}
              onEdit={
                canEditTasks
                  ? (task) => {
                      setEditingTask(task);
                      setTaskModalOpen(true);
                    }
                  : undefined
              }
            />
          ) : (
            <EmptyState
              title="No tasks for this shipment"
              description="Create operational handoff tasks for customs, forwarding, or liner teams."
            />
          )}
        </div>
      )}

      {activeTab === 'collaboration' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Participating Stakeholders ({shpStakeholders.length})
            </h3>
            {canInvite && (
              <button
                type="button"
                onClick={() => setInviteOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
              >
                <UserPlus className="h-3.5 w-3.5" />
                Invite Stakeholder
              </button>
            )}
          </div>
          <StakeholderList
            stakeholders={shpStakeholders}
            onRespondInvitation={respondToInvitation}
          />
        </div>
      )}

      {activeTab === 'timeline' && (
        <div className="space-y-4">
          <h3 className="font-serif text-xl font-semibold text-[#1A1A1A]">
            Chronological Activity Log
          </h3>
          {shpActivities.length > 0 ? (
            <ActivityTimeline events={shpActivities} showShipmentRef={false} />
          ) : (
            <EmptyState
              title="No timeline events"
              description="Workspace updates will be recorded chronologically here."
            />
          )}
        </div>
      )}

      <TaskForm
        open={taskModalOpen}
        shipments={shipments}
        initialTask={editingTask}
        defaultShipmentId={shipment.id}
        onClose={() => setTaskModalOpen(false)}
        onSubmit={(payload) => {
          if (editingTask) {
            updateTask(editingTask.id, payload);
          } else {
            createTask(payload);
          }
        }}
      />

      <InvitationDialog
        open={inviteOpen}
        shipments={shipments}
        defaultShipmentId={shipment.id}
        onClose={() => setInviteOpen(false)}
        onInvite={inviteStakeholder}
      />

      <ShipmentEcosystemPanel shipmentRef={shipment.reference} />
    </div>
  );
};
