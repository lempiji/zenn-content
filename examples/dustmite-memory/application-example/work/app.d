module app;

import config : loadSettings;
import input : readInvoiceLines;
import measurement : Measurement;
import output : saveReport;
import reports : makeReport;
import std.file : exists;
import std.exception : enforce;
import std.stdio : stderr;

void runApplication(string configPath, ref Measurement measurement)
{
    const settings = loadSettings(configPath);
    if (settings.dryRun)
    {
        enforce(exists(settings.input), "missing input");
        stderr.writeln("dry-run: ", settings.kind, " ", settings.input, " -> ", settings.output);
        return;
    }
    if (settings.verbose)
        stderr.writeln("reading invoices: ", settings.input);
    auto lines = readInvoiceLines(settings.input);
    if (settings.verbose)
        stderr.writeln("building ", settings.kind, " from ", lines.length, " rows");
    const report = measurement.observe(() => makeReport(settings.kind, lines));
    saveReport(settings.output, report);
    if (settings.verbose)
        stderr.writeln("wrote ", settings.output);
}
