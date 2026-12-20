module invoice_types;

enum ReportKind { summary, detail, category }

struct Line
{
    string category;
    ulong quantity;
    ulong unitPrice;
    bool cancelled;
}

struct Totals
{
    ulong count;
    ulong total;
    ulong largest;
}

struct CategoryTotals
{
    string category;
    Totals totals;
}

struct Report
{
    ReportKind kind;
    Totals totals;
    ulong[] amounts;
    CategoryTotals[] groups;
}
