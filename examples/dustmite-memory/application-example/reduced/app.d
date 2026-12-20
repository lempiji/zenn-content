import measurement ;
void runApplication(string configPath, ref Measurement measurement)
{
    const settings = loadSettings(configPath);
    auto lines = readInvoiceLines(settings.input);
    const report = measurement.observe(() => makeReport(settings.kind, lines));
    saveReport(settings.output, report);
}
import invoice_types ;
import std;
struct Settings
{
    string input;
    string output;
    ReportKind kind;
}

Settings loadSettings(string path)
{
    Settings settings;
    foreach (line; readText(path).splitLines)
    {
        const separator = line.indexOf('=');
        const key = line[0 .. separator];
        const value = line[separator + 1 .. $];
        switch (key)
        {
            case "input": settings.input = value; break;
            case "output": settings.output = value; break;
            default: new Exception("unknown config key");
        }
    }
    return settings;
}
ulong parseNumber(const(char)[] field)
{
    return to!ulong(field);
}

Line[] readInvoiceLines(string path)
{
    auto file = File(path);
file.readln;
    Line[] lines;
    foreach (line; file.byLineCopy)
    {
        auto fields = line.split(",");
        const quantity = parseNumber(fields[1]);
        const price = parseNumber(fields[2]);
        lines ~= Line([], quantity, price, fields[3] == "1");
    }
    return lines;
}
import std.file : exists, write;
void saveReport(string path, const Report report)
{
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
            break;
        case ReportKind.category:
            csv.put("category,count,total,largest\n");
    }
    write(path, csv.data);
}
void add(ref Totals totals, ulong amount)
{
    ++totals.count;
    totals.total += amount;
    if (amount > totals.largest)
        totals.largest = amount;
}

auto activeAmounts(const(Line)[] lines)
{
    return lines.filter!(line => !line.cancelled)
                .map!((line) {
                    ulong amount = line.quantity * line.unitPrice;
                    return amount;
                });
}

ulong[] itemizedAmounts(const(Line)[] lines)
{
    return activeAmounts(lines).array;
}

Totals summarize(const(Line)[] lines)
{
    Totals result;
    foreach (amount; itemizedAmounts(lines))
        add(result, amount);
    return result;
}

CategoryTotals[] summarizeByCategory()
{
    CategoryTotals[] result;
    return result;
}

Report makeReport(ReportKind kind, const(Line)[] lines)
{
    Report result;
    final switch (kind)
    {
        case ReportKind.summary: result.totals = summarize(lines); break;
        case ReportKind.detail: result.amounts = itemizedAmounts(lines); break;
        case ReportKind.category: result.groups = summarizeByCategory;     }
    return result;
}
