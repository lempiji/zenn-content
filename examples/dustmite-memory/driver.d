// driver.d (workの外に固定)
import core.memory : GC;
import core.stdc.stdio : printf;
import workload : runWorkload;

void main()
{
    const before = GC.allocatedInCurrentThread();
    const result = runWorkload();
    const after = GC.allocatedInCurrentThread();
    assert(after >= before);
    printf("GC_BYTES=%llu CHECKSUM=%llu\n", after - before, result);
}
