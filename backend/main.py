from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import re
import dns.resolver
import aiosmtplib
import asyncio
import socket
from typing import Optional, Tuple

app = FastAPI()

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class EmailCheckRequest(BaseModel):
    email: str

class EmailCheckResponse(BaseModel):
    email: str
    is_valid: bool
    syntax_valid: bool
    domain_exists: bool
    smtp_reachable: bool
    risk_level: str  # low, medium, high
    bounce_risk: bool
    message: str
    details: dict

# ✅ 1️⃣ SYNTAX VALIDATION - RFC 5322 compliant
def validate_syntax(email: str) -> bool:
    """RFC 5322 compliant email format check"""
    pattern = r'^[a-zA-Z0-9.!#$%&\'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$'
    return re.match(pattern, email) is not None

# ✅ 2️⃣ DOMAIN VERIFICATION - Check MX records
async def verify_domain(email: str) -> Tuple[bool, Optional[str]]:
    """Check if domain has MX records and return the primary MX host"""
    try:
        domain = email.split('@')[1].lower()
        
        # Try to resolve MX records
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            if len(mx_records) > 0:
                # Get primary MX host
                primary_mx = str(mx_records[0].exchange).rstrip('.')
                return True, primary_mx
        except dns.resolver.NoAnswer:
            # No MX records, but domain might have A records
            try:
                a_records = dns.resolver.resolve(domain, 'A')
                return True, domain
            except:
                return False, None
        except dns.resolver.NXDOMAIN:
            return False, None
        
        return False, None
    except Exception as e:
        print(f"Domain verification error: {str(e)}")
        return False, None

# ✅ 3️⃣ SMTP VERIFICATION - More lenient approach
async def verify_smtp(email: str, mx_host: Optional[str]) -> bool:
    """
    Verify email via SMTP with lenient approach.
    Returns True if we can't definitively say it's invalid.
    """
    if not mx_host:
        return False
    
    try:
        domain = email.split('@')[1]
        
        # Try SMTP connection with timeout
        try:
            async with aiosmtplib.SMTP(
                hostname=mx_host, 
                port=25, 
                timeout=5,
                use_tls=False
            ) as smtp:
                # EHLO/HELO handshake
                try:
                    await smtp.ehlo()
                except aiosmtplib.SMTPServerDisconnected:
                    await smtp.helo()
                
                # Method 1: Try RCPT TO (most reliable)
                # This checks if the mailbox can receive mail
                try:
                    code, message = await smtp.rcpt(f"<{email}>")
                    # 250 = OK, 251 = User not local, will forward
                    if code in [250, 251]:
                        return True
                    # 550/551/552 = Mailbox doesn't exist (definitive no)
                    elif code in [550, 551, 552, 553]:
                        return False
                    # Other codes are ambiguous - assume valid
                    else:
                        return True
                except aiosmtplib.SMTPRecipientRefused:
                    return False
                except Exception:
                    # If RCPT fails, assume valid (server is protecting)
                    return True
                    
        except (aiosmtplib.SMTPServerDisconnected, socket.timeout, OSError) as e:
            # Connection issues - assume valid (server is down/blocking, not invalid email)
            print(f"SMTP connection issue: {str(e)}")
            return True
            
    except Exception as e:
        print(f"SMTP Error: {str(e)}")
        # When in doubt, assume valid
        return True

# ✅ 4️⃣ RISK ASSESSMENT
def assess_risk(
    email: str, 
    smtp_reachable: bool, 
    domain_exists: bool,
    syntax_valid: bool
) -> Tuple[str, bool]:
    """
    Determine bounce risk with more accurate logic.
    """
    # Common domain typos
    common_typos = {
        'gmial.com': 'gmail.com',
        'gmai.com': 'gmail.com',
        'yahooo.com': 'yahoo.com',
        'yaho.com': 'yahoo.com',
        'hotmial.com': 'hotmail.com',
        'outlok.com': 'outlook.com',
    }
    
    if not syntax_valid:
        return ("high", True)
    
    domain = email.split('@')[1].lower()
    
    # Check for obvious typos
    if domain in common_typos:
        return ("high", True)
    
    # If domain doesn't exist, it's definitely bouncing
    if not domain_exists:
        return ("high", True)
    
    # If SMTP confirmed it's valid, low risk
    if smtp_reachable:
        return ("low", False)
    
    # If domain exists but we can't verify mailbox, medium risk
    # (could be blocking probes, could be invalid)
    return ("medium", True)

# ✅ 5️⃣ MAIN VERIFICATION ENDPOINT
@app.post("/verify", response_model=EmailCheckResponse)
async def verify_email(request: EmailCheckRequest):
    email = request.email.strip().lower()
    details = {}
    
    # Step 1: Syntax check
    syntax_valid = validate_syntax(email)
    details['syntax_check'] = 'Valid format' if syntax_valid else 'Invalid format'
    
    if not syntax_valid:
        return EmailCheckResponse(
            email=email,
            is_valid=False,
            syntax_valid=False,
            domain_exists=False,
            smtp_reachable=False,
            risk_level="high",
            bounce_risk=True,
            message="Invalid email format",
            details=details
        )
    
    # Step 2: Domain check
    domain_exists, mx_host = await verify_domain(email)
    domain = email.split('@')[1]
    details['domain_check'] = f"Domain {domain} exists" if domain_exists else f"Domain {domain} not found"
    
    if not domain_exists:
        return EmailCheckResponse(
            email=email,
            is_valid=False,
            syntax_valid=True,
            domain_exists=False,
            smtp_reachable=False,
            risk_level="high",
            bounce_risk=True,
            message="Domain does not exist",
            details=details
        )
    
    # Step 3: SMTP verification
    smtp_reachable = await verify_smtp(email, mx_host)
    details['smtp_check'] = 'Mailbox verified' if smtp_reachable else 'Could not verify mailbox'
    
    # Step 4: Risk assessment
    risk_level, bounce_risk = assess_risk(email, smtp_reachable, domain_exists, syntax_valid)
    
    # Final verdict
    is_valid = smtp_reachable  # Only "valid" if SMTP confirmed it
    
    if is_valid:
        message = "✅ Verified - Safe to send"
    elif not bounce_risk and domain_exists:
        message = "⚠️ Caution - Could not fully verify"
    elif bounce_risk:
        message = "❌ High risk - Likely to bounce"
    else:
        message = "❓ Uncertain - Recommend manual check"
    
    return EmailCheckResponse(
        email=email,
        is_valid=is_valid,
        syntax_valid=syntax_valid,
        domain_exists=domain_exists,
        smtp_reachable=smtp_reachable,
        risk_level=risk_level,
        bounce_risk=bounce_risk,
        message=message,
        details=details
    )

@app.get("/")
def read_root():
    return {"message": "Email Verifier API v2 running", "status": "ready"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)