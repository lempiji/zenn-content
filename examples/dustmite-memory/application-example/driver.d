module driver;

import measurement : Measurement;
import app : runApplication;
import std.stdio : stderr, writeln;

int main(string[] args)
{
    if (args.length != 2)
    {
        stderr.writeln("usage: invoice-report CONFIG");
        return 2;
    }
    Measurement measurement;
    try
    {
        runApplication(args[1], measurement);
        if (measurement.count == 1)
            writeln("GC_BYTES=", measurement.bytes);
        return 0;
    }
    catch (Exception e)
    {
        stderr.writeln("invoice-report: ", e.msg);
        return 2;
    }
}
