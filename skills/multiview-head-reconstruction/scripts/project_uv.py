"""가시 표면의 여러 색소 이미지를 하나의 정적 UV 텍스처로 투영한다."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image

def footprint(points, height, width):
    """Pixel-center barycentrics in coordinates where integer values are sample centers."""
    if not np.isfinite(points).all():
        return None
    lo = np.maximum(np.ceil(points.min(axis=0)), 0).astype(int)
    hi = np.minimum(np.floor(points.max(axis=0)), (width-1,height-1)).astype(int)
    if np.any(lo > hi):
        return None
    y, x = np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
    a, b, c = points
    u, v = b-a, c-a
    det = u[0]*v[1]-u[1]*v[0]
    if abs(det) < 1e-11:
        return None
    xx, yy = x-a[0], y-a[1]
    s, t = (xx*v[1]-yy*v[0])/det, (u[0]*yy-u[1]*xx)/det
    bary = np.stack([1-s-t,s,t], axis=-1)
    inside = (bary >= -1e-8).all(axis=-1)
    return y[inside], x[inside], bary[inside]

def linear(rgb):
    return np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)

def srgb(rgb):
    rgb = np.clip(rgb,0,1)
    return np.where(rgb <= .0031308, rgb*12.92, 1.055*rgb**(1/2.4)-.055)

def pinhole(points, K):
    v = points @ K.T
    return v[:,:2] / v[:,2,None]

def bake(mesh, views, directory, size, prior=None):
    if size < 1 or not views:
        raise ValueError("관측 뷰와 텍스처 크기를 지정하세요")
    verts, tri = np.asarray(mesh["vertices"],float), np.asarray(mesh["triangles"])
    uv, utri = np.asarray(mesh["uvs"],float), np.asarray(mesh["uv_triangles"])
    if tri.shape != utri.shape or tri.ndim != 2 or tri.shape[1] != 3 or not len(tri):
        raise ValueError("면과 UV 면의 삼각형 대응이 일치해야 합니다")
    for f, vertices in ((tri,verts),(utri,uv)):
        if not np.issubdtype(f.dtype,np.integer) or f.min()<0 or f.max()>=len(vertices) or not np.isfinite(vertices).all():
            raise ValueError("유효하지 않은 좌표 또는 인덱스")
    atlas = np.zeros((size,size,3),dtype=np.float32)
    mass = np.zeros((size,size),dtype=np.float32)
    for item in views:
        R = np.asarray(item["R"],float).reshape(3,3)
        t = np.asarray(item["t"],float).reshape(3)
        K = np.asarray(item["K"],float).reshape(3,3)
        if not np.allclose(R@R.T,np.eye(3),atol=1e-4) or not np.isclose(np.linalg.det(R),1,atol=1e-4) or not np.allclose(K[2],[0,0,1]) or min(K[0,0],K[1,1])<=0:
            raise ValueError("카메라 축과 내·외부 보정값을 확인하세요")
        exposure = float(item.get("exposure",1))
        if not np.isfinite(exposure) or exposure<=0:
            raise ValueError("잘못된 선형 노출")
        rgb = linear(np.asarray(Image.open(directory/item["image"]).convert("RGB"),dtype=np.float32)/255)/exposure
        h,w = rgb.shape[:2]
        if min(h,w)<2:
            raise ValueError("이미지가 너무 작습니다")
        mask = np.asarray(Image.open(directory/item["mask"]).convert("L"),dtype=np.float32)/255 if item.get("mask") else np.ones((h,w))
        if mask.shape!=(h,w):
            raise ValueError("마스크와 원본 크기가 다릅니다")
        camera = verts@R.T+t
        if np.any(camera[:,2]<=0):
            raise ValueError("클리핑 평면을 가로지르는 메시는 앞쪽에서 잘라 입력하세요")
        pix = pinhole(camera,K)
        zbuf = np.full((h,w),np.inf)
        for face in tri:
            hit = footprint(pix[face],h,w)
            if hit is None:
                continue
            yy,xx,bary = hit
            z = 1/(bary @ (1/camera[face,2]))
            zbuf[yy,xx] = np.minimum(zbuf[yy,xx], z)
        for face, texface in zip(tri,utri):
            hit = footprint(uv[texface]*size-.5,size,size)
            if hit is None:
                continue
            yy,xx,bary = hit
            polygon = camera[face]
            normal = np.cross(polygon[1]-polygon[0], polygon[2]-polygon[0])
            norm = np.linalg.norm(normal)
            if norm < 1e-12:
                continue
            samples = bary @ polygon
            cosine = -((samples @ normal)/norm)/np.linalg.norm(samples,axis=1)
            coords = pinhole(samples,K)
            x,y = coords.T
            ix,iy = np.floor(x).astype(int),np.floor(y).astype(int)
            valid = (x>=0)&(y>=0)&(x<w-1)&(y<h-1)&(cosine>.10)
            idx = np.flatnonzero(valid)
            if not len(idx):
                continue
            a,b = ix[idx], iy[idx]
            dx,dy = x[idx]-a, y[idx]-b
            weights = np.zeros(len(idx))
            colors = np.zeros((len(idx),3))
            # Compare each bilinear tap against its expected depth on this same plane.
            # An occluded neighbor cannot bleed foreground color across a silhouette.
            for i,j,coeff in [(0,0,(1-dx)*(1-dy)),(1,0,dx*(1-dy)),(0,1,(1-dx)*dy),(1,1,dx*dy)]:
                uu,vv = a+i,b+j
                rays = np.linalg.solve(K,np.stack([uu,vv,np.ones_like(uu)]))
                den = normal @ rays
                zz = np.divide(normal@polygon[0],den,out=np.full(len(idx),np.inf),where=abs(den)>1e-10)
                front = zbuf[vv,uu]
                seen = np.isfinite(front) & np.isfinite(zz) & (abs(front-zz) <= .001*np.maximum(1e-5,samples[idx,2]))
                coeff = coeff*mask[vv,uu]*seen
                weights += coeff
                colors += rgb[vv,uu]*coeff[:,None]
            geom = cosine[idx]**4
            atlas[yy[idx],xx[idx]] += colors*geom[:,None]
            mass[yy[idx],xx[idx]] += weights*geom
    base = np.zeros_like(atlas) if prior is None else linear(np.asarray(Image.open(prior).convert("RGB"),dtype=np.float32)/255)
    if base.shape!=atlas.shape:
        raise ValueError("이전 텍스처와 출력 크기가 다릅니다")
    np.divide(atlas,mass[:,:,None],out=base,where=mass[:,:,None]>1e-9)
    return np.uint8(np.rint(srgb(base)*255)),np.uint8((mass>1e-9)*255)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("mesh","manifest","output"):
        ap.add_argument(name,type=Path)
    ap.add_argument("--size",type=int,default=1024)
    ap.add_argument("--prior",type=Path)
    opt=ap.parse_args()
    views=json.loads(opt.manifest.read_text(encoding="utf-8-sig"))["views"]
    with np.load(opt.mesh,allow_pickle=False) as arrays:
        image,coverage=bake(arrays,views,opt.manifest.parent,opt.size,opt.prior)
    Image.fromarray(image).save(opt.output)
    Image.fromarray(coverage).save(opt.output.with_name(opt.output.stem+".coverage.png"))

