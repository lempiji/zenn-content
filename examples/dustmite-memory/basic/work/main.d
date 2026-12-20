enum blockSize = 1024;
enum headerSize = 16;

static assert(blockSize % 4096 == 0,
              "block size must be a multiple of 4096");

ubyte[] makeBlock()
{
    auto block = new ubyte[blockSize];
    block[0] = cast(ubyte)headerSize;
    return block;
}
