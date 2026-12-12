import React from 'react';
import { PortOption } from '../../types';
import { StatusBadge } from '../common/StatusBadge';

interface PortRecommendationProps {
  ports: PortOption[];
}

export const PortRecommendation: React.FC<PortRecommendationProps> = ({ ports }) => {
  return (
    <div className="overflow-x-auto border border-[#DDD8D0] bg-white">
      <table className="w-full min-w-[680px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-[#DDD8D0] bg-[#F0EDE7]/70 text-[11px] font-semibold uppercase tracking-wider text-[#77736D]">
            <th className="px-4 py-3">Port / Terminal</th>
            <th className="px-4 py-3">Role</th>
            <th className="px-4 py-3">Est. Congestion</th>
            <th className="px-4 py-3">Est. Avg. Dwell</th>
            <th className="px-4 py-3">Customs EDI</th>
            <th className="px-4 py-3">Planning Rationale</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#DDD8D0]">
          {ports.map((port) => (
            <tr key={port.id} className="hover:bg-[#FAF8F5] transition-colors">
              <td className="px-4 py-3.5">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-[#1A1A1A]">{port.name}</span>
                  {port.recommended && (
                    <span className="border border-[#D94E28]/35 bg-[#D94E28]/10 px-1.5 py-0.5 text-[10px] font-semibold text-[#B43817]">
                      Recommended
                    </span>
                  )}
                </div>
                <span className="text-xs text-[#77736D]">{port.country}</span>
              </td>
              <td className="px-4 py-3.5 text-xs font-medium text-[#1A1A1A]">
                {port.role}
              </td>
              <td className="px-4 py-3.5">
                <StatusBadge
                  status={
                    port.congestionLevel === 'Low'
                      ? 'Validated'
                      : port.congestionLevel === 'Moderate'
                        ? 'Needs Review'
                        : 'Action Required'
                  }
                />
              </td>
              <td className="px-4 py-3.5 text-xs tabular-nums text-[#1A1A1A]">
                {port.avgDwellHours} hrs
              </td>
              <td className="px-4 py-3.5 text-xs text-[#57534E]">
                {port.customsDigitization}
              </td>
              <td className="px-4 py-3.5 text-xs text-[#57534E] max-w-xs">
                {port.rationale}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
