"""Bounded, decimal-first expression evaluator. No eval or Python code execution."""
from decimal import Decimal, DecimalException, localcontext
import math
import re

TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d*)?|\.\d+)([eE][+-]?\d+)?|([a-zA-Z]+)|([+\-*/^()%!]))")
PI = Decimal("3.141592653589793238462643383")
E = Decimal("2.718281828459045235360287471")
MAX_EXPR = 256

class CalcError(ValueError):
    pass

def tokenize(text):
    text = text.strip().translate(str.maketrans({"×":"*", "÷":"/", "−":"-", "π":"pi", "√":"sqrt"})).replace("**", "^")
    if not text or len(text)>MAX_EXPR:
        raise CalcError("Enter an expression (up to 256 characters).")
    pos, tokens = 0, []
    while pos<len(text):
        match=TOKEN.match(text,pos)
        if not match:
            raise CalcError("Invalid expression.")
        num, exponent, ident, op = match.groups()
        tokens.append(("number",num+(exponent or "")) if num else ("name",ident.lower()) if ident else (op,op))
        pos=match.end()
    tokens.append(("end",""))
    return tokens

class Parser:
    def __init__(self,tokens,degrees,ans):
        self.tokens=tokens
        self.pos=0
        self.degrees=degrees
        self.ans=ans

    def take(self):
        token=self.tokens[self.pos]
        self.pos+=1
        return token

    def peek(self):
        return self.tokens[self.pos][0]

    def need(self,kind):
        if self.peek()!=kind:
            raise CalcError("Check parentheses and operators.")
        self.take()

    def expression(self,min_prec=0,depth=0):
        if depth>64:
            raise CalcError("Expression is too deeply nested.")
        kind,val=self.take()
        if kind=="number":
            left=Decimal(val)
        elif kind in ("+","-"):
            left=self.expression(25,depth+1)
            if kind=="-": left=-left
        elif kind=="(":
            left=self.expression(0,depth+1)
            self.need(")")
        elif kind=="name":
            constants={"pi":PI,"e":E,"ans":self.ans}
            if val in constants:
                left=constants[val]
            else:
                self.need("(")
                arg=self.expression(0,depth+1)
                self.need(")")
                left=self.function(val,arg)
        else:
            raise CalcError("Expression is incomplete.")
        while True:
            op=self.peek()
            if op in ("%","!") and min_prec<=40:
                self.take()
                if op=="%": left/=100
                else: left=self.factorial(left)
                continue
            p={"+":10,"-":10,"*":20,"/":20,"^":30}.get(op,-1)
            if p<min_prec: break
            self.take()
            right=self.expression(p+(0 if op=="^" else 1),depth+1)
            if op=="+": left+=right
            elif op=="-": left-=right
            elif op=="*": left*=right
            elif op=="/":
                if not right: raise CalcError("Cannot divide by zero.")
                left/=right
            elif op=="^":
                if abs(right)>1000: raise CalcError("Exponent is too large.")
                left=left**right
        return left

    @staticmethod
    def factorial(x):
        if x!=x.to_integral_value() or x<0 or x>200:
            raise CalcError("Factorial requires a whole number from 0 to 200.")
        return +Decimal(math.factorial(int(x)))

    def function(self,name,x):
        if name=="sqrt": return x.sqrt()
        if name=="abs": return abs(x)
        if name=="ln": return x.ln()
        if name=="log": return x.log10()
        if name=="exp": return x.exp()
        if name=="fact": return self.factorial(x)
        if name in {"sin","cos","tan","asin","acos","atan"}:
            y=float(x)
            if not math.isfinite(y) or abs(y)>1e12:
                raise CalcError("Trigonometry input is too large.")
            if name in {"sin","cos","tan"}:
                if self.degrees:
                    y=math.radians(math.remainder(y,360))
                if name=="tan" and abs(math.cos(y))<1e-14:
                    raise CalcError("Tangent is undefined at this angle.")
                result=getattr(math,name)(y)
                # Remove floating-point residue at exact quadrant angles.
                if name in {"sin","cos","tan"} and abs(result)<1e-15:
                    result=0.0
            else:
                result=getattr(math,name)(y)
                if self.degrees: result=math.degrees(result)
            return Decimal(format(result,".15g"))
        raise CalcError("Unknown function: "+name)

def calculate(text,degrees=True,ans=Decimal(0)):
    try:
        with localcontext() as ctx:
            ctx.prec=28
            ctx.Emax=999
            ctx.Emin=-999
            parser=Parser(tokenize(text),degrees,ans)
            result=+parser.expression()
            if parser.peek()!="end":
                raise CalcError("Use an operator between values.")
            if not result.is_finite():
                raise CalcError("Result is undefined.")
            return result
    except CalcError:
        raise
    except (DecimalException, OverflowError, ValueError):
        raise CalcError("Undefined or out-of-range result.") from None

def display(value):
    if value==0: return "0"
    with localcontext() as ctx:
        ctx.prec=28
        ctx.Emax=999
        ctx.Emin=-999
        value=value.normalize()
    if -9<=value.adjusted()<=15:
        return format(value,"f")
    return format(value,"E").replace("E","e")
