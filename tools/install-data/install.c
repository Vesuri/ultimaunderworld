/* Adapted from Wing Commander 2 tools/install-data/install.c at bd4f356 (manifest/references.tsv). */
/* Native, bounded installer for Ultima Underworld: The Stygian Abyss (Origin, 1992):
 * the game directory from the user's four 1.44 MB floppies, given as a drawer with
 * disk1.img to disk4.img (FAT12 images) or with the files copied from all four disks.
 *
 * It installs what the original INSTALL.EXE installs for the reference machine's
 * answers (tools/dos/install.script, docs/source-inventory.md "The installed tree"):
 * Sound Blaster music, Sound Blaster speech, animating cut scenes. The file table is
 * the original's own INSTALL.DAT (a name, a disk and a group per file): the plain
 * files are copied, every .LZH archive of groups 0 (base), 1 and 5 (animating cut
 * scenes), 2 (speech) and 3 (sound) is unpacked; group 4 (the static cut scenes) is
 * the other answer and is skipped. Members are LHA level 0 or 1, -lh5- or -lh0-, and
 * each decoded member must match its header's CRC-16. Every disk file is checked by
 * SHA-256 before use, and every file written by SHA-256 against the original
 * installer's tree (hashes.h, from manifest/: names and hashes only). DATA/UW.CFG
 * is written for those answers with the speech device off: the Amiga plays no speech
 * yet, and with speech off the game draws the introduction's captions (owner,
 * 2026-11-30, docs/design.md).
 * Destination must be new; on any failure or Ctrl-C the files created are removed. */
#include "io.h"
#include "sha256.h"
#include "hashes.h"
#include <string.h>

#define DISKS 4
#define MAX_FILE 524288UL       /* a disk file: the largest is 322,476 bytes */
#define MAX_MEMBER 1048576UL    /* a decoded member: the largest is 861,008 bytes */
#define MAX_TABLE 2048          /* INSTALL.DAT: 840 bytes */
#define FILES (sizeof installed / sizeof *installed)
#define NAME 32

/* DATA/UW.CFG: <card> <irq> <io> <dma> sound, the same for speech, then <n> cuts; -1
 * takes the card's defaults. Card 3 is the Sound Blaster for music, cut scenes 0 the
 * animating ones, as the original writes them for the reference answers
 * (docs/source-inventory.md); speech card 0 is none, where the original writes 1, the
 * Sound Blaster (the one byte that differs from the pinned tree). */
static const char config[] = "3 -1 -1 -1 sound\r\n0 -1 -1 -1 speech\r\n0 cuts\r\n";

typedef struct { File f; int open; uint32_t data; uint16_t fat[2880]; unsigned clusters; } Disk;
static Disk disk_image[DISKS];
static int images;
static char created[FILES + 8][NAME];
static unsigned count;
static unsigned char written[FILES];

static uint32_t le32(const unsigned char *p)
{ return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24; }
static unsigned le16(const unsigned char *p) { return p[0]|(unsigned)p[1]<<8; }
static int eq(const char *a, const char *b) { return strlen(a)==strlen(b) && !memcmp(a,b,strlen(a)); }
static char upper(char c) { return c>='a' && c<='z' ? (char)(c-32) : c; }
static int path(char *out, const char *dir, const char *name)
{
    unsigned n=strlen(dir), m=strlen(name);
    if(!n || n+m+2>512) return 0;
    memcpy(out,dir,n); if(out[n-1]!=':' && out[n-1]!='/') out[n++]='/';
    memcpy(out+n,name,m+1); return 1;
}
static const Hash *find(const Hash *t, unsigned n, const char *name)
{
    unsigned k;
    for(k=0;k<n;k++) if(eq(t[k].name,name)) return &t[k];
    return 0;
}
static int hashed(const Hash *h, const unsigned char *p, uint32_t n)
{
    SHA256 s; unsigned char out[32];
    if(!h) return 0;
#ifdef INSTALL_PLANT_NO_SHA
    /* Plant build only (test_install.py --sabotage): the SHA-256 gates are off, so
     * the CRC-16 and format gates must catch a damaged member on their own. */
    (void)s; (void)out; (void)p; (void)n; return 1;
#else
    sha_init(&s); sha_update(&s,p,n); sha_final(&s,out);
    return !memcmp(out,h->sha,32);
#endif
}

/* FAT12 image of one 1.44 MB disk: the root directory and the first FAT. */
static int open_image(Disk *d, const char *source, unsigned n)
{
    static char lower[]="disk0.img", upper_[]="Disk0.img", ima[]="disk0.ima";
    static unsigned char b[512*9];
    char target[512];
    unsigned bps, spc, reserved, fats, roots, spf, k;
    lower[4]=upper_[4]=ima[4]=(char)('1'+n);
    if(!(path(target,source,lower) && io_open(&d->f,target,0)) && !(path(target,source,upper_) && io_open(&d->f,target,0))
       && !(path(target,source,ima) && io_open(&d->f,target,0))) return 0;
    d->open=1;
    if(d->f.size!=1474560UL || !io_read(&d->f,b,512)) return 0;
    bps=le16(b+11); spc=b[13]; reserved=le16(b+14); fats=b[16]; roots=le16(b+17); spf=le16(b+22);
    if(bps!=512 || spc!=1 || !reserved || fats<1 || fats>2 || roots!=224 || spf!=9) return 0;
    d->data=(reserved+fats*spf)*512UL+roots*32UL;
    if(!io_seek(&d->f,reserved*512UL) || !io_read(&d->f,b,spf*512)) return 0;
    d->clusters=(unsigned)((d->f.size-d->data)/512);
    if(d->clusters>2878) return 0;
    for(k=0;k<d->clusters+2;k++) {
        unsigned e=k+k/2;
        d->fat[k]=(uint16_t)(k&1?le16(b+e)>>4:le16(b+e)&0xfff);
    }
    return 1;
}
/* The whole root-directory file NAME (upper case 8.3) of an image into buf; its
 * size, 0 when missing or bad (a chain outside the disk, too long or too short). */
static uint32_t read_image(Disk *d, const char *name, unsigned char *buf)
{
    static unsigned char root[224*32];
    unsigned char *e=0;
    char n83[11];
    unsigned k, j, c, hops=0;
    uint32_t size, got=0;
    memset(n83,' ',11);
    for(k=0,j=0;name[k] && name[k]!='.';k++) if(j<8) n83[j++]=name[k];
    if(name[k]=='.') for(k++,j=8;name[k];k++) if(j<11) n83[j++]=name[k];
    if(!io_seek(&d->f,d->data-sizeof root) || !io_read(&d->f,root,sizeof root)) return 0;
    for(k=0;k<224;k++) {
        if(!root[32*k]) break;
        if(!memcmp(root+32*k,n83,11) && !(root[32*k+11]&0x18)) { e=root+32*k; break; }
    }
    if(!e) return 0;
    size=le32(e+28); c=le16(e+26);
    if(!size || size>MAX_FILE) return 0;
    while(got<size) {
        uint32_t n=size-got>512?512:size-got;
        if(c<2 || c>=d->clusters+2 || ++hops>d->clusters || !io_seek(&d->f,d->data+(c-2)*512UL)
           || !io_read(&d->f,buf+got,n)) return 0;
        got+=n; c=d->fat[c];
    }
    return c>=0xff8?size:0;
}
static uint32_t read_disk_file(const char *source, unsigned n, const char *name, unsigned char *buf)
{
    File f={0}; char target[512]; uint32_t size;
    if(images) return n>=1 && n<=DISKS ? read_image(&disk_image[n-1],name,buf) : 0;
    if(!path(target,source,name) || !io_open(&f,target,0)) return 0;
    size=f.size;
    if(!size || size>MAX_FILE || !io_read(&f,buf,size)) size=0;
    io_close(&f);
    return size;
}

/* CRC-16 of LHA (polynomial A001h reflected, initial 0). */
static uint16_t crc_table[256];
static void crc_init(void)
{
    unsigned k, b;
    for(k=0;k<256;k++) {
        unsigned c=k;
        for(b=0;b<8;b++) c=c&1?(c>>1)^0xa001:c>>1;
        crc_table[k]=(uint16_t)c;
    }
}
static unsigned crc16(const unsigned char *p, uint32_t n)
{
    unsigned c=0;
    while(n--) c=(c>>8)^crc_table[(c^*p++)&0xff];
    return c;
}

/* -lh5-: blocks of static Huffman codes, MSB-first bits, an 8 KiB window. Each block
 * holds its code count (16 bits), the code-length code (up to 19 lengths), the
 * literal/length code (up to 510 lengths) and the position code (up to 14). */
#define NC 510
#define NT 19
#define NP 14
#define FAST 10
typedef struct { uint16_t count[17], sym[NC], fast[1<<FAST]; int constant; } Huff;
static Huff code_c, code_t, code_p;
static const unsigned char *in_p;
static uint32_t in_n, in_pos, bitbuf;
static int bitcount, bad;

static void fill(void)
{
    while(bitcount<=24) {
        unsigned char b=0;
        if(in_pos<in_n) b=in_p[in_pos];   /* past the end: zeros, the lookahead only */
        in_pos++;
        bitbuf|=(uint32_t)b<<(24-bitcount); bitcount+=8;
    }
}
static unsigned peek(int n) { return (unsigned)(bitbuf>>(32-n)); }
static void drop(int n) { bitbuf<<=n; bitcount-=n; fill(); }
static unsigned bits(int n) { unsigned v; if(!n) return 0; v=peek(n); drop(n); return v; }

/* A canonical code from its lengths (shorter codes first, then by symbol); refuses an
 * over-subscribed or incomplete set. */
static int build(Huff *h, const unsigned char *len, unsigned n)
{
    uint16_t offs[17];
    unsigned k, l;
    long left=1;
    memset(h->count,0,sizeof h->count);
    h->constant=-1;
    for(k=0;k<n;k++) { if(len[k]>16) return 0; h->count[len[k]]++; }
    for(l=1;l<=16;l++) { left<<=1; left-=h->count[l]; if(left<0) return 0; }
    if(left) return 0;
    offs[1]=0;
    for(l=1;l<16;l++) offs[l+1]=(uint16_t)(offs[l]+h->count[l]);
    for(k=0;k<n;k++) if(len[k]) h->sym[offs[len[k]]++]=(uint16_t)k;
    memset(h->fast,0,sizeof h->fast);
    {
        unsigned code=0, index=0;
        for(l=1;l<=FAST;l++) {
            for(k=0;k<h->count[l];k++,code++,index++) {
                unsigned f, span=1u<<(FAST-l);
                for(f=0;f<span;f++) h->fast[(code<<(FAST-l))+f]=(uint16_t)(l<<12|h->sym[index]);
            }
            code<<=1;
        }
    }
    return 1;
}
static unsigned decode(const Huff *h)
{
    unsigned e, code=0, first=0, index=0, l, c=peek(16);
    if(h->constant>=0) return (unsigned)h->constant;
    e=h->fast[c>>(16-FAST)];
    if(e) { drop((int)(e>>12)); return e&0xfff; }
    for(l=1;l<=16;l++) {
        unsigned n=h->count[l];
        code|=(c>>(16-l))&1;
        if(code-first<n) { drop((int)l); return h->sym[index+code-first]; }
        index+=n; first+=n; first<<=1; code<<=1;
    }
    bad=1;                          /* cannot happen with a complete code */
    return 0;
}
static int read_pt(Huff *h, unsigned nn, int nbit, int special)
{
    unsigned char len[NT];
    unsigned i=0, n=bits(nbit);
    if(!n) {
        unsigned c=bits(nbit);
        if(c>=nn) return 0;
        h->constant=(int)c; return 1;
    }
    if(n>nn) return 0;
    while(i<n) {
        unsigned c=peek(3);
        if(c==7) {
            uint32_t mask=1UL<<28;
            while(bitbuf&mask) { mask>>=1; c++; if(c>16) return 0; }
            drop((int)c-3);
        } else drop(3);
        len[i++]=(unsigned char)c;
        if((int)i==special) {
            unsigned z=bits(2);
            while(z-- && i<nn) len[i++]=0;
        }
    }
    while(i<nn) len[i++]=0;
    return build(h,len,nn);
}
static int read_c(void)
{
    static unsigned char len[NC];
    unsigned i=0, n=bits(9);
    if(!n) {
        unsigned c=bits(9);
        if(c>=NC) return 0;
        code_c.constant=(int)c; return 1;
    }
    if(n>NC) return 0;
    while(i<n) {
        unsigned c=decode(&code_t);
        if(c<=2) {
            unsigned z=c==0?1:c==1?bits(4)+3:bits(9)+20;
            if(z>n-i) return 0;
            while(z--) len[i++]=0;
        } else len[i++]=(unsigned char)(c-2);
    }
    while(i<NC) len[i++]=0;
    return build(&code_c,len,NC);
}
static int lh5(const unsigned char *in, uint32_t n, unsigned char *out, uint32_t size)
{
    uint32_t got=0, block=0;
    in_p=in; in_n=n; in_pos=0; bitbuf=0; bitcount=0; bad=0;
    fill();
    while(got<size) {
        unsigned c;
        if(!block) {
            block=bits(16);
            if(!block || !read_pt(&code_t,NT,5,3) || !read_c() || !read_pt(&code_p,NP,4,-1)) return 0;
        }
        block--;
        c=decode(&code_c);
        if(c<256) out[got++]=(unsigned char)c;
        else {
            uint32_t length=c-253, distance;
            unsigned p=decode(&code_p);
            if(p>=NP) return 0;
            distance=(p>1?(1UL<<(p-1))+bits((int)p-1):p)+1;
            if(distance>got || length>size-got) return 0;
            while(length--) { out[got]=out[got-distance]; got++; }
        }
        /* The bits taken (fetched less those still buffered) stay within the stream. */
        if(bad || in_pos*8-(uint32_t)bitcount>n*8) return 0;
    }
    return 1;
}

static int write_file(const char *dest, const char *name, const unsigned char *p, uint32_t n)
{
    File f={0}; char target[512];
    const Hash *h=find(installed,FILES,name);
    if(!h || written[h-installed] || !hashed(h,p,n)) return 0;
    if(!path(target,dest,name) || io_exists(target) || !io_open(&f,target,1)) return 0;
    memcpy(created[count++],name,strlen(name)+1);
    written[h-installed]=1;
    if(!io_write(&f,p,n)) { io_close(&f); return 0; }
    return io_close(&f);
}
/* The directory of NAME (DATA/UW.CFG: DATA), made once. */
static int directory(const char *dest, const char *name)
{
    char dir[NAME], target[512];
    unsigned k, j;
    for(k=0;name[k] && name[k]!='/';k++);
    if(!name[k]) return 1;
    if(k>=NAME) return 0;
    memcpy(dir,name,k); dir[k]=0;
    for(j=0;j<count;j++) if(eq(created[j],dir)) return 1;
    if(!path(target,dest,dir) || !io_mkdir(target)) return 0;
    memcpy(created[count++],dir,k+1);
    return 1;
}

/* An LHA archive's members (levels 0 and 1, -lh5- or -lh0-) into the destination.
 * The name is the header's, after the level-1 directory header, with '\' and FFh
 * as '/', upper case; only A-Z 0-9 . _ - and one '/' level are taken. */
static int unpack(const char *dest, const char *archive, const unsigned char *a, uint32_t n, unsigned char *out,
                  unsigned *files)
{
    uint32_t pos=0;
    unsigned members=0;
    while(pos<n && a[pos]) {
        char name[NAME];
        unsigned hsize, level, k, sum=0, crc, slash=0, nlen;
        uint32_t packed, size, end;
        int stored;
        if(io_cancelled()) return 0;
        if(pos+24>n) return 0;
        hsize=a[pos]+2u; level=a[pos+20];
        if(pos+hsize>n || hsize<24 || level>1) { io_message("LHA header not taken (level 0 or 1 only):"); io_message(archive); return 0; }
        for(k=2;k<hsize;k++) sum+=a[pos+k];
        if((sum&0xff)!=a[pos+1]) { io_message("LHA header checksum is bad:"); io_message(archive); return 0; }
        if(!memcmp(a+pos+2,"-lh5-",5)) stored=0;
        else if(!memcmp(a+pos+2,"-lh0-",5)) stored=1;
        else { io_message("LHA method not taken (-lh5- and -lh0- only):"); io_message(archive); return 0; }
        packed=le32(a+pos+7); size=le32(a+pos+11);
        nlen=a[pos+21];
        if(22+nlen+(level?5:2)>hsize) return 0;
        crc=le16(a+pos+22+nlen);
        name[0]=0;
        end=pos+hsize;
        if(level==1) {
            unsigned ext=le16(a+end-2);
            while(ext) {
                if(ext<3 || end+ext>n || ext>packed) return 0;
                if(a[end]==2) {             /* directory: the name's prefix */
                    unsigned d=ext-3;
                    if(d+1>=NAME) return 0;
                    memcpy(name,a+end+1,d); name[d]=0;
                }
                packed-=ext; end+=ext;
                ext=le16(a+end-2);
            }
        }
        k=strlen(name);
        if(k+nlen>=NAME) return 0;
        memcpy(name+k,a+pos+22,nlen); name[k+nlen]=0;
        for(k=0;name[k];k++) {
            char c=name[k];
            if(c=='\\' || c==(char)0xff) c='/';
            c=upper(c);
            if(c=='/') { if(!k || slash++ || !name[k+1]) return 0; }
            else if(!((c>='A' && c<='Z') || (c>='0' && c<='9') || c=='.' || c=='_' || c=='-')) return 0;
            name[k]=c;
        }
        if(end+packed>n || size>MAX_MEMBER) return 0;
        if(stored && packed==size) memcpy(out,a+end,size);
        else if(stored || !lh5(a+end,packed,out,size)) { io_message("Unpacking failed:"); io_message(name); return 0; }
        if(crc16(out,size)!=crc) { io_message("CRC-16 does not match the LHA header:"); io_message(name); return 0; }
        if(!directory(dest,name) || !write_file(dest,name,out,size)) {
            io_message("Unpacked file differs from the original installer's or write failed:"); io_message(name); return 0;
        }
        ++*files; ++members;
        pos=end+packed;
    }
    return members && pos<=n;
}

int install_data(const char *source, const char *dest, const char *temp)
{
    static unsigned char *in, *out, table[MAX_TABLE+1];
    char target[512], name[NAME];
    unsigned k, files=0;
    uint32_t n, t;
    int ok=0;
    (void)temp; count=0; images=0;
    memset(written,0,sizeof written);
    crc_init();
    if(io_exists(dest)) { io_message("Destination exists; refusing to replace files."); return 20; }
    in=io_alloc(MAX_FILE); out=io_alloc(MAX_MEMBER);
    if(!in || !out) { io_message("Not enough memory: the installer needs 1.5 MB."); goto done; }
    io_message("Checking the Ultima Underworld disks...");
    if(!path(target,source,"INSTALL.DAT") || !io_exists(target)) {
        for(k=0;k<DISKS;k++) if(!open_image(&disk_image[k],source,k)) {
            io_message("Disk images or files missing. Need disk1.img to disk4.img, or the files of all four disks in one drawer.");
            goto done;
        }
        images=1;
    }
    n=read_disk_file(source,1,"INSTALL.DAT",in);
    if(!n || n>MAX_TABLE || !hashed(find(disk,sizeof disk/sizeof *disk,"INSTALL.DAT"),in,n)) {
        io_message("Unsupported disks: INSTALL.DAT is missing or changed. Use the Ultima Underworld floppies.");
        goto done;
    }
    memcpy(table,in,n); table[n]=0;
    if(!io_mkdir(dest)) goto done;
    memcpy(created[count++],"",1);
    io_message("Installing Ultima Underworld...");
    for(t=0;t<n;) {
        unsigned j=0, d, group;
        const Hash *h;
        uint32_t size;
        if(io_cancelled()) goto done;
        while(t<n && table[t]!=' ') { if(j+1>=NAME) goto done; name[j++]=upper((char)table[t++]); }
        name[j]=0;
        if(t+6>n || table[t]!=' ' || table[t+2]!=' ' || table[t+4]!='\r' || table[t+5]!='\n') goto done;
        d=table[t+1]-'0'; group=table[t+3]-'0'; t+=6;
        h=find(disk,sizeof disk/sizeof *disk,name);
        if(!h || h->disk!=d || group>5) { io_message("INSTALL.DAT names an unknown file:"); io_message(name); goto done; }
        if(group==4) continue;      /* the static cut scenes: not the answer taken */
        size=read_disk_file(source,d,name,in);
        if(!size || !hashed(h,in,size)) {
            io_message("A disk file is missing or damaged. Use the Ultima Underworld floppies:");
            io_message(name);
            goto done;
        }
        j=strlen(name);
        if(j>4 && eq(name+j-4,".LZH")) {
            if(!unpack(dest,name,in,size,out,&files)) goto done;
        } else {
            if(!write_file(dest,name,in,size)) { io_message("Write failed:"); io_message(name); goto done; }
            files++;
        }
    }
    if(!directory(dest,"DATA/UW.CFG") || !write_file(dest,"DATA/UW.CFG",(const unsigned char *)config,sizeof config-1)) {
        io_message("Write failed: DATA/UW.CFG"); goto done;
    }
    files++;
    if(files!=FILES) { io_message("Unexpected file count: the disks do not give the original installer's tree."); goto done; }
    ok=1; io_message("Installed the 297 Ultima Underworld files.");
done:
    for(k=0;k<DISKS;k++) if(disk_image[k].open) { io_close(&disk_image[k].f); disk_image[k].open=0; }
    io_free(in); io_free(out); in=out=0;
    if(!ok) {
        while(count) {
            --count;
            if(!created[count][0]) io_remove(dest);
            else if(path(target,dest,created[count])) io_remove(target);
        }
        io_message("Installation failed or cancelled; existing installations were not changed.");
    }
    return ok?0:20;
}
