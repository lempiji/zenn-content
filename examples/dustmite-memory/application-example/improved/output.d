module output;

import invoice_types : Report, ReportKind;
import std.array : appender;
import std.exception : enforce;
import std.file : exists, write;
import std.format : formattedWrite;

void saveReport(string path, const ref Report report)
{
    enforce(!exists(path), "output already exists");
    auto csv = appender!string;
    final switch (report.kind)
    {
        case ReportKind.summary:
            csv.put("count,total,largest\n");
            auto t = report.totals;
            csv.formattedWrite("%s,%s,%s\n", t.count, t.total, t.largest);
            break;
        case ReportKind.detail:
            csv.put("amount\n");
            foreach (amount; report.amounts)
                csv.formattedWrite("%s\n", amount);
            break;
        case ReportKind.category:
            csv.put("category,count,total,largest\n");
            foreach (ref group; report.groups)
                csv.formattedWrite("%s,%s,%s,%s\n", group.category,
                    group.totals.count, group.totals.total, group.totals.largest);
            break;
    }
    write(path, csv.data);
}
