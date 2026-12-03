"""Compare rendered candidates using measurable image properties and review gates."""
import cv2
import numpy as np

RUBRIC={"composition":20,"grouping":15,"authenticity":15,"realism":15,"ingredients":10,
        "identity":10,"continuity":5,"typography":5,"diversity":5}


def image_metrics(image):
    sample=np.asarray(image.convert("RGB").resize((260,300)))
    hsv=cv2.cvtColor(sample,cv2.COLOR_RGB2HSV)
    l=cv2.cvtColor(sample,cv2.COLOR_RGB2GRAY)
    edges=np.abs(cv2.Laplacian(l.astype(np.float32),cv2.CV_32F))
    weights=(np.minimum(edges,65)+hsv[:,:,1]*.18)*((l<244)|(hsv[:,:,1]>20))
    yy,xx=np.indices(l.shape)
    mass=max(float(weights.sum()),1)
    white=float((l>=246).mean())
    return {"white_fraction":round(white,4),"saliency_center":[round(float((xx*weights).sum()/mass/259),4),
                round(float((yy*weights).sum()/mass/299),4)],
            "contrast":round(float(l.std()),3),"detail":round(float(np.clip(edges,0,65).mean()),3),
            "dominant_saturation":round(float(np.percentile(hsv[:,:,1],80)),3)}


def estimate(image, candidate, proof, strategy_memory):
    m=image_metrics(image)
    x,y=m["saliency_center"]
    balance=max(0,1-abs(x-.5)*1.5-abs(y-.53)*1.1)
    reserve=max(0,1-abs(m["white_fraction"]-.48)*1.45)
    legibility=min(1,m["detail"]/5.5)
    result=candidate.geometric_score+7*balance+6*reserve+4*legibility
    result+=min(4,len(proof["ingredients"])*3)-4.5*strategy_memory.count(candidate.strategy)
    findings=[]
    if m["white_fraction"]>.79:
        findings.append("Very sparse tonal coverage. Explore larger staging context or improved native photos.")
    if m["contrast"]<17:
        findings.append("Weak visual contrast. Compare directional light and material separation in the source photography.")
    if abs(x-.5)>.22:
        findings.append("Visual mass is pushed to one side. Test the alternate reading direction.")
    return {"rank":round(result,3),"image_metrics":m,"findings":findings,
            "rubric_status":"requires independent review","rubric":RUBRIC}


def verify_human_review(record, proof_sha, policies=None):
    """Check a named review of one specific artifact without synthesizing its scores."""
    rubric=policies or RUBRIC
    if sum(rubric.values())!=100 or any(v<0 for v in rubric.values()):
        raise ValueError("Rubric must total 100 points")
    if record.get("proof_sha256")!=proof_sha or not record.get("reviewer"):
        raise ValueError("Named reviewer and matching proof SHA-256 required")
    scores=record.get("scores",{})
    if set(scores)!=set(rubric) or any(type(v) not in (int,float) or not 0<=v<=rubric[k] for k,v in scores.items()):
        raise ValueError("Supply each human rubric score within its configured range")
    gates=record.get("gates",{})
    required=("authenticity","technical","printer")
    return {"score":sum(scores.values()),"passed":sum(scores.values())>=90 and all(gates.get(k) is True for k in required),
            "reviewer":record["reviewer"],"proof_sha256":proof_sha}
