import React, { useEffect, useState } from 'react';
import { FilePlus2 } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { SimplifiedDocumentCenter } from '../../components/documents/SimplifiedDocumentCenter';
import { DocumentChecklist } from '../../components/documents/DocumentChecklist';
import { DocumentGeneratorModal } from '../../components/documents/DocumentGeneratorModal';
import { EmptyState } from '../../components/common/EmptyState';
import { DocumentTemplateSummary } from '../../types';
import { fetchDocumentTemplatesApi } from '../../services/ecosystemApi';

export const DocumentCentrePage: React.FC = () => {
  const {
    user,
    shipments,
    checklists,
    ecosystemOverview,
    refreshEcosystem,
  } = useApp();

  const [generatorOpen, setGeneratorOpen] = useState(false);
  const [permittedTemplates, setPermittedTemplates] = useState<DocumentTemplateSummary[]>([]);

  useEffect(() => {
    let active = true;
    fetchDocumentTemplatesApi(user.id, user.role)
      .then((list) => {
        if (active) setPermittedTemplates(list);
      })
      .catch(() => {
        if (active) setPermittedTemplates([]);
      });
    return () => {
      active = false;
    };
  }, [user.id, user.role]);

  const ecosystemDocs = ecosystemOverview?.documents ?? [];

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Trade Documentation & Verification"
        title="Shipment Document Center"
        description="Drag and drop shipment documents for AI classification, field comparison, secure S3/PostgreSQL storage, and role-based sharing."
        actions={
          permittedTemplates.length > 0 ? (
            <button
              type="button"
              onClick={() => setGeneratorOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#BC3E22]"
            >
              <FilePlus2 className="h-3.5 w-3.5" />
              Generate from Template
            </button>
          ) : undefined
        }
      />

      <SimplifiedDocumentCenter
        shipments={shipments}
        documents={ecosystemDocs}
        onRefresh={refreshEcosystem}
      />

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
            Shipment Document Checklist
          </h2>
          <span className="text-xs text-[#77736D] tabular-nums">
            {checklists.filter((c) => c.status === 'Verified').length}/
            {checklists.length} verified
          </span>
        </div>
        {checklists.length > 0 ? (
          <DocumentChecklist items={checklists} />
        ) : (
          <EmptyState
            title="No checklist items yet"
            description="Create or join a shipment to view its required document checklist."
          />
        )}
      </section>

      <DocumentGeneratorModal
        open={generatorOpen}
        onClose={() => setGeneratorOpen(false)}
      />
    </div>
  );
};
