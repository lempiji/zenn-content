module reports;

import invoice_types : CategoryTotals, Line, Report, ReportKind, Totals;
import std.algorithm.iteration : filter, map;
import std.algorithm.sorting : sort;
import std.array : array;
import std.exception : enforce;

private void add(ref Totals totals, ulong amount)
{
    enforce(amount <= ulong.max - totals.total, "total overflows");
    ++totals.count;
    totals.total += amount;
    if (amount > totals.largest)
        totals.largest = amount;
}

private auto activeAmounts(const(Line)[] lines)
{
    return lines.filter!(line => !line.cancelled)
                .map!((line) {
                    ulong amount = line.quantity * line.unitPrice;
                    return amount;
                });
}

private ulong[] itemizedAmounts(const(Line)[] lines)
{
    return activeAmounts(lines).array;
}

private Totals summarize(const(Line)[] lines)
{
    Totals result;
    foreach (amount; itemizedAmounts(lines))
        add(result, amount);
    return result;
}

private CategoryTotals[] summarizeByCategory(const(Line)[] lines)
{
    Totals[string] totals;
    foreach (const ref line; lines)
        if (!line.cancelled)
        {
            const amount = line.quantity * line.unitPrice;
            if (auto existing = line.category in totals)
                add(*existing, amount);
            else
            {
                Totals group;
                add(group, amount);
                totals[line.category] = group;
            }
        }
    CategoryTotals[] result;
    foreach (category, group; totals)
        result ~= CategoryTotals(category, group);
    result.sort!((a, b) => a.category < b.category);
    return result;
}

Report makeReport(ReportKind kind, const(Line)[] lines)
{
    Report result;
    result.kind = kind;
    final switch (kind)
    {
        case ReportKind.summary: result.totals = summarize(lines); break;
        case ReportKind.detail: result.amounts = itemizedAmounts(lines); break;
        case ReportKind.category: result.groups = summarizeByCategory(lines); break;
    }
    return result;
}
