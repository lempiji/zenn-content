module input;

import invoice_types : Line;
import std.conv : to;
import std.exception : enforce;
import std.stdio : File;
import std.string : split, strip;

private ulong parseNumber(scope const(char)[] field)
{
    enforce(field.length, "empty numeric field");
    foreach (digit; field)
        enforce(digit >= '0' && digit <= '9', "invalid numeric field");
    return to!ulong(field);
}

Line[] readInvoiceLines(string path)
{
    auto file = File(path, "r");
    enforce(file.readln().strip == "category,quantity,unit_price,cancelled",
            "invalid invoice header");
    Line[] lines;
    foreach (line; file.byLineCopy)
    {
        auto fields = line.strip.split(",");
        enforce(fields.length == 4, "invoice row requires four fields");
        enforce(fields[0] == "A" || fields[0] == "B" || fields[0] == "C",
                "invalid category");
        const quantity = parseNumber(fields[1]);
        const price = parseNumber(fields[2]);
        enforce(price == 0 || quantity <= ulong.max / price, "amount overflows");
        enforce(fields[3] == "0" || fields[3] == "1", "invalid cancellation flag");
        lines ~= Line(fields[0].idup, quantity, price, fields[3] == "1");
    }
    return lines;
}
