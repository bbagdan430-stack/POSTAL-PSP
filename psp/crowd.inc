// Within one camera snap, marching band members often share a complete
// animation frame, rotation and lighting. Replay indexed pixels AND depth,
// so the engine can still draw the individual child instrument normally.
namespace {
struct BandPose {
    struct Pixel {short z; unsigned char x,y,color;};
    Pixel pixels[512];
    int count,light,xoff,yoff,parent;
    const void *points,*mesh,*texture,*lighting;
    float transform[16];
    bool matches(CSprite3 *s,int l,int x,int y,const void *lit)const{
        return points==s->m_psop && mesh==s->m_pmesh && texture==s->m_ptex &&
            light==l && lighting==lit && xoff==x && yoff==y &&
            !memcmp(transform,s->m_ptrans->T,sizeof transform);
    }
    void replay(RImage *dst,int x,int y,RZBuffer *zb)const{
        for(int i=0;i<count;i++){
            const auto &p=pixels[i];
            if(unsigned(x+p.x)>=unsigned(dst->m_sWidth) || unsigned(y+p.y)>=unsigned(dst->m_sHeight))continue;
            dst->m_pData[(y+p.y)*dst->m_lPitch+x+p.x]=p.color;
            zb->m_pBuf[p.y*zb->m_lP+p.x]=p.z;
        }
    }
    bool capture(CSprite3 *s,int l,int ox,int oy,const void *lit,
                 RImage *dst,int x,int y,RZBuffer *zb,int cx,int cy,int r,const BandPose *body){
        int cursor=0;
        count=0;
        for(int j=cy-r;j<=cy+r;j++){
            auto row=zb->m_pBuf+j*zb->m_lP;
            for(int i=cx-r;i<=cx+r;i++){
                if(row[i]==ZB_MIN_Z)continue;
                // A clipped child and its body can render into different
                // color buffers. Only record fragments that changed depth.
                if(body){
                    while(cursor<body->count){
                        const auto &b=body->pixels[cursor];
                        if(b.y>j || (b.y==j && b.x>=i))break;
                        ++cursor;
                    }
                    if(cursor<body->count){
                        const auto &b=body->pixels[cursor];
                        if(b.x==i && b.y==j && b.z==row[i])continue;
                    }
                }
                if(count==512 || x+i<0 || y+j<0 || x+i>=dst->m_sWidth || y+j>=dst->m_sHeight)return false;
                auto &p=pixels[count++];
                p.x=i;p.y=j;p.z=row[i];
                p.color=dst->m_pData[(y+j)*dst->m_lPitch+x+i];
            }
        }
        points=s->m_psop;mesh=s->m_pmesh;texture=s->m_ptex;
        light=l;lighting=lit;xoff=ox;yoff=oy;
        memcpy(transform,s->m_ptrans->T,sizeof transform);
        return count>0;
    }
};
static BandPose bandPoses[8];
static int bandCount,lastPose;
static CSprite3 *lastRoot;
}
void postalBeginSnap(){bandCount=0;lastRoot=nullptr;lastPose=-1;}
