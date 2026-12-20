// work/workload.d
module workload;

void expensive()
{
    auto scratch = new ubyte[1024 * 1024];
    scratch[0] = 7;
}

void incidental()
{
    auto scratch = new ubyte[4096];
    scratch[0] = 3;
}

ulong runWorkload()
{
    expensive();
    incidental();
    return 42;
}
