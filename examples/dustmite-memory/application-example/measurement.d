module measurement;

import core.memory : GC;
import invoice_types : Report;
import std.exception : enforce;

struct Measurement
{
    size_t count;
    ulong bytes;

    Report observe(scope Report delegate() operation)
    {
        enforce(count == 0, "duplicate observation");
        const before = GC.allocatedInCurrentThread();
        auto result = operation();
        const after = GC.allocatedInCurrentThread();
        enforce(after >= before, "invalid GC counter");
        bytes = after - before;
        ++count;
        return result;
    }
}
