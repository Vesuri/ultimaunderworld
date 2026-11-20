/* Copied from Wing Commander 2 src/main.cpp at bd4f356 (manifest/references.tsv). */
#include "Uw.h"

int main(int argc, char** argv)
{
    Uw swotl;
    if (!swotl.isRunnable()) {
        return 20; // AmigaDOS FAIL
    }
    swotl.run();
    return 0;
}
