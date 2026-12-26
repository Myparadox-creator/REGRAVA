import { Download } from "lucide-react";
import { exportReport } from "../utils/reportExport";

interface ExportReportButtonsProps {
  baseName: string;
  title: string;
  data: unknown;
  disabled?: boolean;
  disabledReason?: string;
}

export default function ExportReportButtons({ baseName, title, data, disabled = false, disabledReason }: ExportReportButtonsProps) {
  const buttonClass = "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#15181F] border border-[#252932] text-xs font-medium text-[#D1D5DC] hover:border-[#7657FF] hover:text-white transition-colors disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:border-[#252932]";
  return (
    <div className="flex items-center gap-2" title={disabled ? disabledReason : undefined}>
      <button type="button" disabled={disabled} className={buttonClass} onClick={() => exportReport("json", baseName, title, data)}>
        <Download className="w-3.5 h-3.5" /> Export JSON
      </button>
      <button type="button" disabled={disabled} className={buttonClass} onClick={() => exportReport("markdown", baseName, title, data)}>
        <Download className="w-3.5 h-3.5" /> Export Markdown
      </button>
    </div>
  );
}
