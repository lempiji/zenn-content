module config;

import invoice_types : ReportKind;
import std.exception : enforce;
import std.file : readText;
import std.string : splitLines, strip;

struct Settings
{
    string input;
    string output;
    ReportKind kind;
    bool verbose;
    bool dryRun;
}

private bool parseBool(string value)
{
    if (value == "true")
        return true;
    enforce(value == "false", "invalid boolean");
    return false;
}

Settings loadSettings(string path)
{
    Settings settings;
    bool[string] seen;
    foreach (line; readText(path).splitLines)
    {
        import std.string : indexOf;
        const separator = line.indexOf('=');
        enforce(separator > 0, "invalid config line");
        const key = line[0 .. separator].strip;
        const value = line[separator + 1 .. $].strip;
        enforce(value.length && key !in seen, "empty or duplicate config entry");
        seen[key] = true;
        switch (key)
        {
            case "input": settings.input = value; break;
            case "output": settings.output = value; break;
            case "verbose": settings.verbose = parseBool(value); break;
            case "dry_run": settings.dryRun = parseBool(value); break;
            case "kind":
                switch (value)
                {
                    case "summary": settings.kind = ReportKind.summary; break;
                    case "detail": settings.kind = ReportKind.detail; break;
                    case "category": settings.kind = ReportKind.category; break;
                    default: throw new Exception("unknown report kind");
                }
                break;
            default: throw new Exception("unknown config key");
        }
    }
    enforce(seen.length == 5, "config requires input, output, kind, verbose and dry_run");
    enforce(settings.input != settings.output, "input and output must differ");
    return settings;
}
