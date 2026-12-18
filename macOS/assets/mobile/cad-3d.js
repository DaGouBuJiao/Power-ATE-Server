(()=>{var ou=Object.create;var xl=Object.defineProperty;var au=Object.getOwnPropertyDescriptor;var lu=Object.getOwnPropertyNames;var cu=Object.getPrototypeOf,hu=Object.prototype.hasOwnProperty;var uu=(n,t)=>()=>(t||n((t={exports:{}}).exports,t),t.exports);var fu=(n,t,e,i)=>{if(t&&typeof t=="object"||typeof t=="function")for(let r of lu(t))!hu.call(n,r)&&r!==e&&xl(n,r,{get:()=>t[r],enumerable:!(i=au(t,r))||i.enumerable});return n};var du=(n,t,e)=>(e=n!=null?ou(cu(n)):{},fu(t||!n||!n.__esModule?xl(e,"default",{value:n,enumerable:!0}):e,n));var Ch=uu((Z_,go)=>{(function(){"use strict";var n={};n.version="6.4.2.2",n.use_lines=!0,n.use_xyz=!1;var t=!1;typeof go<"u"&&go.exports?(go.exports=n,t=!0):(typeof define=="function"&&define.amd&&define(n),typeof document<"u"?window.ClipperLib=n:self.ClipperLib=n);var e;if(t){var i="chrome";e="Netscape"}else{var i=navigator.userAgent.toString().toLowerCase();e=navigator.appName}var r={};i.indexOf("chrome")!=-1&&i.indexOf("chromium")==-1?r.chrome=1:r.chrome=0,i.indexOf("chromium")!=-1?r.chromium=1:r.chromium=0,i.indexOf("safari")!=-1&&i.indexOf("chrome")==-1&&i.indexOf("chromium")==-1?r.safari=1:r.safari=0,i.indexOf("firefox")!=-1?r.firefox=1:r.firefox=0,i.indexOf("firefox/17")!=-1?r.firefox17=1:r.firefox17=0,i.indexOf("firefox/15")!=-1?r.firefox15=1:r.firefox15=0,i.indexOf("firefox/3")!=-1?r.firefox3=1:r.firefox3=0,i.indexOf("opera")!=-1?r.opera=1:r.opera=0,i.indexOf("msie 10")!=-1?r.msie10=1:r.msie10=0,i.indexOf("msie 9")!=-1?r.msie9=1:r.msie9=0,i.indexOf("msie 8")!=-1?r.msie8=1:r.msie8=0,i.indexOf("msie 7")!=-1?r.msie7=1:r.msie7=0,i.indexOf("msie ")!=-1?r.msie=1:r.msie=0,n.biginteger_used=null;var o,c=0xdeadbeefcafe,l=(c&16777215)==15715070;function u(s,a,h){n.biginteger_used=1,s!=null&&(typeof s=="number"&&typeof a>"u"?this.fromInt(s):typeof s=="number"?this.fromNumber(s,a,h):a==null&&typeof s!="string"?this.fromString(s,256):this.fromString(s,a))}function f(){return new u(null,void 0,void 0)}function p(s,a,h,d,g,b){for(;--b>=0;){var C=a*this[s++]+h[d]+g;g=Math.floor(C/67108864),h[d++]=C&67108863}return g}function m(s,a,h,d,g,b){for(var C=a&32767,G=a>>15;--b>=0;){var X=this[s]&32767,it=this[s++]>>15,xt=G*X+it*C;X=C*X+((xt&32767)<<15)+h[d]+(g&1073741823),g=(X>>>30)+(xt>>>15)+G*it+(g>>>30),h[d++]=X&1073741823}return g}function _(s,a,h,d,g,b){for(var C=a&16383,G=a>>14;--b>=0;){var X=this[s]&16383,it=this[s++]>>14,xt=G*X+it*C;X=C*X+((xt&16383)<<14)+h[d]+g,g=(X>>28)+(xt>>14)+G*it,h[d++]=X&268435455}return g}l&&e=="Microsoft Internet Explorer"?(u.prototype.am=m,o=30):l&&e!="Netscape"?(u.prototype.am=p,o=26):(u.prototype.am=_,o=28),u.prototype.DB=o,u.prototype.DM=(1<<o)-1,u.prototype.DV=1<<o;var v=52;u.prototype.FV=Math.pow(2,v),u.prototype.F1=v-o,u.prototype.F2=2*o-v;var M="0123456789abcdefghijklmnopqrstuvwxyz",T=new Array,y,x;for(y=48,x=0;x<=9;++x)T[y++]=x;for(y=97,x=10;x<36;++x)T[y++]=x;for(y=65,x=10;x<36;++x)T[y++]=x;function L(s){return M.charAt(s)}function S(s,a){var h=T[s.charCodeAt(a)];return h??-1}function I(s){for(var a=this.t-1;a>=0;--a)s[a]=this[a];s.t=this.t,s.s=this.s}function H(s){this.t=1,this.s=s<0?-1:0,s>0?this[0]=s:s<-1?this[0]=s+this.DV:this.t=0}function F(s){var a=f();return a.fromInt(s),a}function B(s,a){var h;if(a==16)h=4;else if(a==8)h=3;else if(a==256)h=8;else if(a==2)h=1;else if(a==32)h=5;else if(a==4)h=2;else{this.fromRadix(s,a);return}this.t=0,this.s=0;for(var d=s.length,g=!1,b=0;--d>=0;){var C=h==8?s[d]&255:S(s,d);if(C<0){s.charAt(d)=="-"&&(g=!0);continue}g=!1,b==0?this[this.t++]=C:b+h>this.DB?(this[this.t-1]|=(C&(1<<this.DB-b)-1)<<b,this[this.t++]=C>>this.DB-b):this[this.t-1]|=C<<b,b+=h,b>=this.DB&&(b-=this.DB)}h==8&&(s[0]&128)!=0&&(this.s=-1,b>0&&(this[this.t-1]|=(1<<this.DB-b)-1<<b)),this.clamp(),g&&u.ZERO.subTo(this,this)}function et(){for(var s=this.s&this.DM;this.t>0&&this[this.t-1]==s;)--this.t}function ft(s){if(this.s<0)return"-"+this.negate().toString(s);var a;if(s==16)a=4;else if(s==8)a=3;else if(s==2)a=1;else if(s==32)a=5;else if(s==4)a=2;else return this.toRadix(s);var h=(1<<a)-1,d,g=!1,b="",C=this.t,G=this.DB-C*this.DB%a;if(C-- >0)for(G<this.DB&&(d=this[C]>>G)>0&&(g=!0,b=L(d));C>=0;)G<a?(d=(this[C]&(1<<G)-1)<<a-G,d|=this[--C]>>(G+=this.DB-a)):(d=this[C]>>(G-=a)&h,G<=0&&(G+=this.DB,--C)),d>0&&(g=!0),g&&(b+=L(d));return g?b:"0"}function E(){var s=f();return u.ZERO.subTo(this,s),s}function w(){return this.s<0?this.negate():this}function J(s){var a=this.s-s.s;if(a!=0)return a;var h=this.t;if(a=h-s.t,a!=0)return this.s<0?-a:a;for(;--h>=0;)if((a=this[h]-s[h])!=0)return a;return 0}function j(s){var a=1,h;return(h=s>>>16)!=0&&(s=h,a+=16),(h=s>>8)!=0&&(s=h,a+=8),(h=s>>4)!=0&&(s=h,a+=4),(h=s>>2)!=0&&(s=h,a+=2),(h=s>>1)!=0&&(s=h,a+=1),a}function U(){return this.t<=0?0:this.DB*(this.t-1)+j(this[this.t-1]^this.s&this.DM)}function O(s,a){var h;for(h=this.t-1;h>=0;--h)a[h+s]=this[h];for(h=s-1;h>=0;--h)a[h]=0;a.t=this.t+s,a.s=this.s}function q(s,a){for(var h=s;h<this.t;++h)a[h-s]=this[h];a.t=Math.max(this.t-s,0),a.s=this.s}function N(s,a){var h=s%this.DB,d=this.DB-h,g=(1<<d)-1,b=Math.floor(s/this.DB),C=this.s<<h&this.DM,G;for(G=this.t-1;G>=0;--G)a[G+b+1]=this[G]>>d|C,C=(this[G]&g)<<h;for(G=b-1;G>=0;--G)a[G]=0;a[b]=C,a.t=this.t+b+1,a.s=this.s,a.clamp()}function P(s,a){a.s=this.s;var h=Math.floor(s/this.DB);if(h>=this.t){a.t=0;return}var d=s%this.DB,g=this.DB-d,b=(1<<d)-1;a[0]=this[h]>>d;for(var C=h+1;C<this.t;++C)a[C-h-1]|=(this[C]&b)<<g,a[C-h]=this[C]>>d;d>0&&(a[this.t-h-1]|=(this.s&b)<<g),a.t=this.t-h,a.clamp()}function W(s,a){for(var h=0,d=0,g=Math.min(s.t,this.t);h<g;)d+=this[h]-s[h],a[h++]=d&this.DM,d>>=this.DB;if(s.t<this.t){for(d-=s.s;h<this.t;)d+=this[h],a[h++]=d&this.DM,d>>=this.DB;d+=this.s}else{for(d+=this.s;h<s.t;)d-=s[h],a[h++]=d&this.DM,d>>=this.DB;d-=s.s}a.s=d<0?-1:0,d<-1?a[h++]=this.DV+d:d>0&&(a[h++]=d),a.t=h,a.clamp()}function Z(s,a){var h=this.abs(),d=s.abs(),g=h.t;for(a.t=g+d.t;--g>=0;)a[g]=0;for(g=0;g<d.t;++g)a[g+h.t]=h.am(0,d[g],a,g,0,h.t);a.s=0,a.clamp(),this.s!=s.s&&u.ZERO.subTo(a,a)}function K(s){for(var a=this.abs(),h=s.t=2*a.t;--h>=0;)s[h]=0;for(h=0;h<a.t-1;++h){var d=a.am(h,a[h],s,2*h,0,1);(s[h+a.t]+=a.am(h+1,2*a[h],s,2*h+1,d,a.t-h-1))>=a.DV&&(s[h+a.t]-=a.DV,s[h+a.t+1]=1)}s.t>0&&(s[s.t-1]+=a.am(h,a[h],s,2*h,0,1)),s.s=0,s.clamp()}function $(s,a,h){var d=s.abs();if(!(d.t<=0)){var g=this.abs();if(g.t<d.t){a!=null&&a.fromInt(0),h!=null&&this.copyTo(h);return}h==null&&(h=f());var b=f(),C=this.s,G=s.s,X=this.DB-j(d[d.t-1]);X>0?(d.lShiftTo(X,b),g.lShiftTo(X,h)):(d.copyTo(b),g.copyTo(h));var it=b.t,xt=b[it-1];if(xt!=0){var pt=xt*(1<<this.F1)+(it>1?b[it-2]>>this.F2:0),Ot=this.FV/pt,Kt=(1<<this.F1)/pt,le=1<<this.F2,he=h.t,_e=he-it,tn=a??f();for(b.dlShiftTo(_e,tn),h.compareTo(tn)>=0&&(h[h.t++]=1,h.subTo(tn,h)),u.ONE.dlShiftTo(it,tn),tn.subTo(b,b);b.t<it;)b[b.t++]=0;for(;--_e>=0;){var Tn=h[--he]==xt?this.DM:Math.floor(h[he]*Ot+(h[he-1]+le)*Kt);if((h[he]+=b.am(0,Tn,h,_e,0,it))<Tn)for(b.dlShiftTo(_e,tn),h.subTo(tn,h);h[he]<--Tn;)h.subTo(tn,h)}a!=null&&(h.drShiftTo(it,a),C!=G&&u.ZERO.subTo(a,a)),h.t=it,h.clamp(),X>0&&h.rShiftTo(X,h),C<0&&u.ZERO.subTo(h,h)}}}function Tt(s){var a=f();return this.abs().divRemTo(s,null,a),this.s<0&&a.compareTo(u.ZERO)>0&&s.subTo(a,a),a}function nt(s){this.m=s}function dt(s){return s.s<0||s.compareTo(this.m)>=0?s.mod(this.m):s}function mt(s){return s}function At(s){s.divRemTo(this.m,null,s)}function Pt(s,a,h){s.multiplyTo(a,h),this.reduce(h)}function wt(s,a){s.squareTo(a),this.reduce(a)}nt.prototype.convert=dt,nt.prototype.revert=mt,nt.prototype.reduce=At,nt.prototype.mulTo=Pt,nt.prototype.sqrTo=wt;function kt(){if(this.t<1)return 0;var s=this[0];if((s&1)==0)return 0;var a=s&3;return a=a*(2-(s&15)*a)&15,a=a*(2-(s&255)*a)&255,a=a*(2-((s&65535)*a&65535))&65535,a=a*(2-s*a%this.DV)%this.DV,a>0?this.DV-a:-a}function Ut(s){this.m=s,this.mp=s.invDigit(),this.mpl=this.mp&32767,this.mph=this.mp>>15,this.um=(1<<s.DB-15)-1,this.mt2=2*s.t}function k(s){var a=f();return s.abs().dlShiftTo(this.m.t,a),a.divRemTo(this.m,null,a),s.s<0&&a.compareTo(u.ZERO)>0&&this.m.subTo(a,a),a}function St(s){var a=f();return s.copyTo(a),this.reduce(a),a}function ct(s){for(;s.t<=this.mt2;)s[s.t++]=0;for(var a=0;a<this.m.t;++a){var h=s[a]&32767,d=h*this.mpl+((h*this.mph+(s[a]>>15)*this.mpl&this.um)<<15)&s.DM;for(h=a+this.m.t,s[h]+=this.m.am(0,d,s,a,0,this.m.t);s[h]>=s.DV;)s[h]-=s.DV,s[++h]++}s.clamp(),s.drShiftTo(this.m.t,s),s.compareTo(this.m)>=0&&s.subTo(this.m,s)}function vt(s,a){s.squareTo(a),this.reduce(a)}function ht(s,a,h){s.multiplyTo(a,h),this.reduce(h)}Ut.prototype.convert=k,Ut.prototype.revert=St,Ut.prototype.reduce=ct,Ut.prototype.mulTo=ht,Ut.prototype.sqrTo=vt;function zt(){return(this.t>0?this[0]&1:this.s)==0}function It(s,a){if(s>4294967295||s<1)return u.ONE;var h=f(),d=f(),g=a.convert(this),b=j(s)-1;for(g.copyTo(h);--b>=0;)if(a.sqrTo(h,d),(s&1<<b)>0)a.mulTo(d,g,h);else{var C=h;h=d,d=C}return a.revert(h)}function R(s,a){var h;return s<256||a.isEven()?h=new nt(a):h=new Ut(a),this.exp(s,h)}u.prototype.copyTo=I,u.prototype.fromInt=H,u.prototype.fromString=B,u.prototype.clamp=et,u.prototype.dlShiftTo=O,u.prototype.drShiftTo=q,u.prototype.lShiftTo=N,u.prototype.rShiftTo=P,u.prototype.subTo=W,u.prototype.multiplyTo=Z,u.prototype.squareTo=K,u.prototype.divRemTo=$,u.prototype.invDigit=kt,u.prototype.isEven=zt,u.prototype.exp=It,u.prototype.toString=ft,u.prototype.negate=E,u.prototype.abs=w,u.prototype.compareTo=J,u.prototype.bitLength=U,u.prototype.mod=Tt,u.prototype.modPowInt=R,u.ZERO=F(0),u.ONE=F(1);function A(){var s=f();return this.copyTo(s),s}function Q(){if(this.s<0){if(this.t==1)return this[0]-this.DV;if(this.t==0)return-1}else{if(this.t==1)return this[0];if(this.t==0)return 0}return(this[1]&(1<<32-this.DB)-1)<<this.DB|this[0]}function st(){return this.t==0?this.s:this[0]<<24>>24}function at(){return this.t==0?this.s:this[0]<<16>>16}function ut(s){return Math.floor(Math.LN2*this.DB/Math.log(s))}function Lt(){return this.s<0?-1:this.t<=0||this.t==1&&this[0]<=0?0:1}function _t(s){if(s==null&&(s=10),this.signum()==0||s<2||s>36)return"0";var a=this.chunkSize(s),h=Math.pow(s,a),d=F(h),g=f(),b=f(),C="";for(this.divRemTo(d,g,b);g.signum()>0;)C=(h+b.intValue()).toString(s).substr(1)+C,g.divRemTo(d,g,b);return b.intValue().toString(s)+C}function Ct(s,a){this.fromInt(0),a==null&&(a=10);for(var h=this.chunkSize(a),d=Math.pow(a,h),g=!1,b=0,C=0,G=0;G<s.length;++G){var X=S(s,G);if(X<0){s.charAt(G)=="-"&&this.signum()==0&&(g=!0);continue}C=a*C+X,++b>=h&&(this.dMultiply(d),this.dAddOffset(C,0),b=0,C=0)}b>0&&(this.dMultiply(Math.pow(a,b)),this.dAddOffset(C,0)),g&&u.ZERO.subTo(this,this)}function Vt(s,a,h){if(typeof a=="number")if(s<2)this.fromInt(1);else for(this.fromNumber(s,h),this.testBit(s-1)||this.bitwiseTo(u.ONE.shiftLeft(s-1),Dt,this),this.isEven()&&this.dAddOffset(1,0);!this.isProbablePrime(a);)this.dAddOffset(2,0),this.bitLength()>s&&this.subTo(u.ONE.shiftLeft(s-1),this);else{var d=new Array,g=s&7;d.length=(s>>3)+1,a.nextBytes(d),g>0?d[0]&=(1<<g)-1:d[0]=0,this.fromString(d,256)}}function qt(){var s=this.t,a=new Array;a[0]=this.s;var h=this.DB-s*this.DB%8,d,g=0;if(s-- >0)for(h<this.DB&&(d=this[s]>>h)!=(this.s&this.DM)>>h&&(a[g++]=d|this.s<<this.DB-h);s>=0;)h<8?(d=(this[s]&(1<<h)-1)<<8-h,d|=this[--s]>>(h+=this.DB-8)):(d=this[s]>>(h-=8)&255,h<=0&&(h+=this.DB,--s)),(d&128)!=0&&(d|=-256),g==0&&(this.s&128)!=(d&128)&&++g,(g>0||d!=this.s)&&(a[g++]=d);return a}function gt(s){return this.compareTo(s)==0}function te(s){return this.compareTo(s)<0?this:s}function ee(s){return this.compareTo(s)>0?this:s}function $t(s,a,h){var d,g,b=Math.min(s.t,this.t);for(d=0;d<b;++d)h[d]=a(this[d],s[d]);if(s.t<this.t){for(g=s.s&this.DM,d=b;d<this.t;++d)h[d]=a(this[d],g);h.t=this.t}else{for(g=this.s&this.DM,d=b;d<s.t;++d)h[d]=a(g,s[d]);h.t=s.t}h.s=a(this.s,s.s),h.clamp()}function Gt(s,a){return s&a}function Ft(s){var a=f();return this.bitwiseTo(s,Gt,a),a}function Dt(s,a){return s|a}function V(s){var a=f();return this.bitwiseTo(s,Dt,a),a}function yt(s,a){return s^a}function Nt(s){var a=f();return this.bitwiseTo(s,yt,a),a}function Xt(s,a){return s&~a}function z(s){var a=f();return this.bitwiseTo(s,Xt,a),a}function Et(){for(var s=f(),a=0;a<this.t;++a)s[a]=this.DM&~this[a];return s.t=this.t,s.s=~this.s,s}function Mt(s){var a=f();return s<0?this.rShiftTo(-s,a):this.lShiftTo(s,a),a}function Ht(s){var a=f();return s<0?this.lShiftTo(-s,a):this.rShiftTo(s,a),a}function Yt(s){if(s==0)return-1;var a=0;return(s&65535)==0&&(s>>=16,a+=16),(s&255)==0&&(s>>=8,a+=8),(s&15)==0&&(s>>=4,a+=4),(s&3)==0&&(s>>=2,a+=2),(s&1)==0&&++a,a}function ue(){for(var s=0;s<this.t;++s)if(this[s]!=0)return s*this.DB+Yt(this[s]);return this.s<0?this.t*this.DB:-1}function ae(s){for(var a=0;s!=0;)s&=s-1,++a;return a}function pe(){for(var s=0,a=this.s&this.DM,h=0;h<this.t;++h)s+=ae(this[h]^a);return s}function Re(s){var a=Math.floor(s/this.DB);return a>=this.t?this.s!=0:(this[a]&1<<s%this.DB)!=0}function fe(s,a){var h=u.ONE.shiftLeft(s);return this.bitwiseTo(h,a,h),h}function be(s){return this.changeBit(s,Dt)}function He(s){return this.changeBit(s,Xt)}function Qs(s){return this.changeBit(s,yt)}function bo(s,a){for(var h=0,d=0,g=Math.min(s.t,this.t);h<g;)d+=this[h]+s[h],a[h++]=d&this.DM,d>>=this.DB;if(s.t<this.t){for(d+=s.s;h<this.t;)d+=this[h],a[h++]=d&this.DM,d>>=this.DB;d+=this.s}else{for(d+=this.s;h<s.t;)d+=s[h],a[h++]=d&this.DM,d>>=this.DB;d+=s.s}a.s=d<0?-1:0,d>0?a[h++]=d:d<-1&&(a[h++]=this.DV+d),a.t=h,a.clamp()}function Ri(s){var a=f();return this.addTo(s,a),a}function tr(s){var a=f();return this.subTo(s,a),a}function Li(s){var a=f();return this.multiplyTo(s,a),a}function er(){var s=f();return this.squareTo(s),s}function nr(s){var a=f();return this.divRemTo(s,a,null),a}function To(s){var a=f();return this.divRemTo(s,null,a),a}function Eo(s){var a=f(),h=f();return this.divRemTo(s,a,h),new Array(a,h)}function wo(s){this[this.t]=this.am(0,s-1,this,0,0,this.t),++this.t,this.clamp()}function D(s,a){if(s!=0){for(;this.t<=a;)this[this.t++]=0;for(this[a]+=s;this[a]>=this.DV;)this[a]-=this.DV,++a>=this.t&&(this[this.t++]=0),++this[a]}}function tt(){}function ot(s){return s}function lt(s,a,h){s.multiplyTo(a,h)}function rt(s,a){s.squareTo(a)}tt.prototype.convert=ot,tt.prototype.revert=ot,tt.prototype.mulTo=lt,tt.prototype.sqrTo=rt;function Bt(s){return this.exp(s,new tt)}function Wt(s,a,h){var d=Math.min(this.t+s.t,a);for(h.s=0,h.t=d;d>0;)h[--d]=0;var g;for(g=h.t-this.t;d<g;++d)h[d+this.t]=this.am(0,s[d],h,d,0,this.t);for(g=Math.min(s.t,a);d<g;++d)this.am(0,s[d],h,d,0,a-d);h.clamp()}function Jt(s,a,h){--a;var d=h.t=this.t+s.t-a;for(h.s=0;--d>=0;)h[d]=0;for(d=Math.max(a-this.t,0);d<s.t;++d)h[this.t+d-a]=this.am(a-d,s[d],h,0,0,this.t+d-a);h.clamp(),h.drShiftTo(1,h)}function Zt(s){this.r2=f(),this.q3=f(),u.ONE.dlShiftTo(2*s.t,this.r2),this.mu=this.r2.divide(s),this.m=s}function se(s){if(s.s<0||s.t>2*this.m.t)return s.mod(this.m);if(s.compareTo(this.m)<0)return s;var a=f();return s.copyTo(a),this.reduce(a),a}function jt(s){return s}function ne(s){for(s.drShiftTo(this.m.t-1,this.r2),s.t>this.m.t+1&&(s.t=this.m.t+1,s.clamp()),this.mu.multiplyUpperTo(this.r2,this.m.t+1,this.q3),this.m.multiplyLowerTo(this.q3,this.m.t+1,this.r2);s.compareTo(this.r2)<0;)s.dAddOffset(1,this.m.t+1);for(s.subTo(this.r2,s);s.compareTo(this.m)>=0;)s.subTo(this.m,s)}function Te(s,a){s.squareTo(a),this.reduce(a)}function qe(s,a,h){s.multiplyTo(a,h),this.reduce(h)}Zt.prototype.convert=se,Zt.prototype.revert=jt,Zt.prototype.reduce=ne,Zt.prototype.mulTo=qe,Zt.prototype.sqrTo=Te;function Pe(s,a){var h=s.bitLength(),d,g=F(1),b;if(h<=0)return g;h<18?d=1:h<48?d=3:h<144?d=4:h<768?d=5:d=6,h<8?b=new nt(a):a.isEven()?b=new Zt(a):b=new Ut(a);var C=new Array,G=3,X=d-1,it=(1<<d)-1;if(C[1]=b.convert(this),d>1){var xt=f();for(b.sqrTo(C[1],xt);G<=it;)C[G]=f(),b.mulTo(xt,C[G-2],C[G]),G+=2}var pt=s.t-1,Ot,Kt=!0,le=f(),he;for(h=j(s[pt])-1;pt>=0;){for(h>=X?Ot=s[pt]>>h-X&it:(Ot=(s[pt]&(1<<h+1)-1)<<X-h,pt>0&&(Ot|=s[pt-1]>>this.DB+h-X)),G=d;(Ot&1)==0;)Ot>>=1,--G;if((h-=G)<0&&(h+=this.DB,--pt),Kt)C[Ot].copyTo(g),Kt=!1;else{for(;G>1;)b.sqrTo(g,le),b.sqrTo(le,g),G-=2;G>0?b.sqrTo(g,le):(he=g,g=le,le=he),b.mulTo(le,C[Ot],g)}for(;pt>=0&&(s[pt]&1<<h)==0;)b.sqrTo(g,le),he=g,g=le,le=he,--h<0&&(h=this.DB-1,--pt)}return b.revert(g)}function pn(s){var a=this.s<0?this.negate():this.clone(),h=s.s<0?s.negate():s.clone();if(a.compareTo(h)<0){var d=a;a=h,h=d}var g=a.getLowestSetBit(),b=h.getLowestSetBit();if(b<0)return a;for(g<b&&(b=g),b>0&&(a.rShiftTo(b,a),h.rShiftTo(b,h));a.signum()>0;)(g=a.getLowestSetBit())>0&&a.rShiftTo(g,a),(g=h.getLowestSetBit())>0&&h.rShiftTo(g,h),a.compareTo(h)>=0?(a.subTo(h,a),a.rShiftTo(1,a)):(h.subTo(a,h),h.rShiftTo(1,h));return b>0&&h.lShiftTo(b,h),h}function ye(s){if(s<=0)return 0;var a=this.DV%s,h=this.s<0?s-1:0;if(this.t>0)if(a==0)h=this[0]%s;else for(var d=this.t-1;d>=0;--d)h=(a*h+this[d])%s;return h}function re(s){var a=s.isEven();if(this.isEven()&&a||s.signum()==0)return u.ZERO;for(var h=s.clone(),d=this.clone(),g=F(1),b=F(0),C=F(0),G=F(1);h.signum()!=0;){for(;h.isEven();)h.rShiftTo(1,h),a?((!g.isEven()||!b.isEven())&&(g.addTo(this,g),b.subTo(s,b)),g.rShiftTo(1,g)):b.isEven()||b.subTo(s,b),b.rShiftTo(1,b);for(;d.isEven();)d.rShiftTo(1,d),a?((!C.isEven()||!G.isEven())&&(C.addTo(this,C),G.subTo(s,G)),C.rShiftTo(1,C)):G.isEven()||G.subTo(s,G),G.rShiftTo(1,G);h.compareTo(d)>=0?(h.subTo(d,h),a&&g.subTo(C,g),b.subTo(G,b)):(d.subTo(h,d),a&&C.subTo(g,C),G.subTo(b,G))}if(d.compareTo(u.ONE)!=0)return u.ZERO;if(G.compareTo(s)>=0)return G.subtract(s);if(G.signum()<0)G.addTo(s,G);else return G;return G.signum()<0?G.add(s):G}var Le=[2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59,61,67,71,73,79,83,89,97,101,103,107,109,113,127,131,137,139,149,151,157,163,167,173,179,181,191,193,197,199,211,223,227,229,233,239,241,251,257,263,269,271,277,281,283,293,307,311,313,317,331,337,347,349,353,359,367,373,379,383,389,397,401,409,419,421,431,433,439,443,449,457,461,463,467,479,487,491,499,503,509,521,523,541,547,557,563,569,571,577,587,593,599,601,607,613,617,619,631,641,643,647,653,659,661,673,677,683,691,701,709,719,727,733,739,743,751,757,761,769,773,787,797,809,811,821,823,827,829,839,853,857,859,863,877,881,883,887,907,911,919,929,937,941,947,953,967,971,977,983,991,997],Me=(1<<26)/Le[Le.length-1];function Rn(s){var a,h=this.abs();if(h.t==1&&h[0]<=Le[Le.length-1]){for(a=0;a<Le.length;++a)if(h[0]==Le[a])return!0;return!1}if(h.isEven())return!1;for(a=1;a<Le.length;){for(var d=Le[a],g=a+1;g<Le.length&&d<Me;)d*=Le[g++];for(d=h.modInt(d);a<g;)if(d%Le[a++]==0)return!1}return h.millerRabin(s)}function ir(s){var a=this.subtract(u.ONE),h=a.getLowestSetBit();if(h<=0)return!1;var d=a.shiftRight(h);s=s+1>>1,s>Le.length&&(s=Le.length);for(var g=f(),b=0;b<s;++b){g.fromInt(Le[Math.floor(Math.random()*Le.length)]);var C=g.modPow(d,this);if(C.compareTo(u.ONE)!=0&&C.compareTo(a)!=0){for(var G=1;G++<h&&C.compareTo(a)!=0;)if(C=C.modPowInt(2,this),C.compareTo(u.ONE)==0)return!1;if(C.compareTo(a)!=0)return!1}}return!0}u.prototype.chunkSize=ut,u.prototype.toRadix=_t,u.prototype.fromRadix=Ct,u.prototype.fromNumber=Vt,u.prototype.bitwiseTo=$t,u.prototype.changeBit=fe,u.prototype.addTo=bo,u.prototype.dMultiply=wo,u.prototype.dAddOffset=D,u.prototype.multiplyLowerTo=Wt,u.prototype.multiplyUpperTo=Jt,u.prototype.modInt=ye,u.prototype.millerRabin=ir,u.prototype.clone=A,u.prototype.intValue=Q,u.prototype.byteValue=st,u.prototype.shortValue=at,u.prototype.signum=Lt,u.prototype.toByteArray=qt,u.prototype.equals=gt,u.prototype.min=te,u.prototype.max=ee,u.prototype.and=Ft,u.prototype.or=V,u.prototype.xor=Nt,u.prototype.andNot=z,u.prototype.not=Et,u.prototype.shiftLeft=Mt,u.prototype.shiftRight=Ht,u.prototype.getLowestSetBit=ue,u.prototype.bitCount=pe,u.prototype.testBit=Re,u.prototype.setBit=be,u.prototype.clearBit=He,u.prototype.flipBit=Qs,u.prototype.add=Ri,u.prototype.subtract=tr,u.prototype.multiply=Li,u.prototype.divide=nr,u.prototype.remainder=To,u.prototype.divideAndRemainder=Eo,u.prototype.modPow=Pe,u.prototype.modInverse=re,u.prototype.pow=Bt,u.prototype.gcd=pn,u.prototype.isProbablePrime=Rn,u.prototype.square=er;var Qt=u;Qt.prototype.IsNegative=function(){return this.compareTo(Qt.ZERO)==-1},Qt.op_Equality=function(s,a){return s.compareTo(a)==0},Qt.op_Inequality=function(s,a){return s.compareTo(a)!=0},Qt.op_GreaterThan=function(s,a){return s.compareTo(a)>0},Qt.op_LessThan=function(s,a){return s.compareTo(a)<0},Qt.op_Addition=function(s,a){return new Qt(s,void 0,void 0).add(new Qt(a,void 0,void 0))},Qt.op_Subtraction=function(s,a){return new Qt(s,void 0,void 0).subtract(new Qt(a,void 0,void 0))},Qt.Int128Mul=function(s,a){return new Qt(s,void 0,void 0).multiply(new Qt(a,void 0,void 0))},Qt.op_Division=function(s,a){return s.divide(a)},Qt.prototype.ToDouble=function(){return parseFloat(this.toString())};var Di=function(s,a){var h;if(typeof Object.getOwnPropertyNames>"u"){for(h in a.prototype)(typeof s.prototype[h]>"u"||s.prototype[h]===Object.prototype[h])&&(s.prototype[h]=a.prototype[h]);for(h in a)typeof s[h]>"u"&&(s[h]=a[h]);s.$baseCtor=a}else{for(var d=Object.getOwnPropertyNames(a.prototype),g=0;g<d.length;g++)typeof Object.getOwnPropertyDescriptor(s.prototype,d[g])>"u"&&Object.defineProperty(s.prototype,d[g],Object.getOwnPropertyDescriptor(a.prototype,d[g]));for(h in a)typeof s[h]>"u"&&(s[h]=a[h]);s.$baseCtor=a}};n.Path=function(){return[]},n.Path.prototype.push=Array.prototype.push,n.Paths=function(){return[]},n.Paths.prototype.push=Array.prototype.push,n.DoublePoint=function(){var s=arguments;this.X=0,this.Y=0,s.length===1?(this.X=s[0].X,this.Y=s[0].Y):s.length===2&&(this.X=s[0],this.Y=s[1])},n.DoublePoint0=function(){this.X=0,this.Y=0},n.DoublePoint0.prototype=n.DoublePoint.prototype,n.DoublePoint1=function(s){this.X=s.X,this.Y=s.Y},n.DoublePoint1.prototype=n.DoublePoint.prototype,n.DoublePoint2=function(s,a){this.X=s,this.Y=a},n.DoublePoint2.prototype=n.DoublePoint.prototype,n.PolyNode=function(){this.m_Parent=null,this.m_polygon=new n.Path,this.m_Index=0,this.m_jointype=0,this.m_endtype=0,this.m_Childs=[],this.IsOpen=!1},n.PolyNode.prototype.IsHoleNode=function(){for(var s=!0,a=this.m_Parent;a!==null;)s=!s,a=a.m_Parent;return s},n.PolyNode.prototype.ChildCount=function(){return this.m_Childs.length},n.PolyNode.prototype.Contour=function(){return this.m_polygon},n.PolyNode.prototype.AddChild=function(s){var a=this.m_Childs.length;this.m_Childs.push(s),s.m_Parent=this,s.m_Index=a},n.PolyNode.prototype.GetNext=function(){return this.m_Childs.length>0?this.m_Childs[0]:this.GetNextSiblingUp()},n.PolyNode.prototype.GetNextSiblingUp=function(){return this.m_Parent===null?null:this.m_Index===this.m_Parent.m_Childs.length-1?this.m_Parent.GetNextSiblingUp():this.m_Parent.m_Childs[this.m_Index+1]},n.PolyNode.prototype.Childs=function(){return this.m_Childs},n.PolyNode.prototype.Parent=function(){return this.m_Parent},n.PolyNode.prototype.IsHole=function(){return this.IsHoleNode()},n.PolyTree=function(){this.m_AllPolys=[],n.PolyNode.call(this)},n.PolyTree.prototype.Clear=function(){for(var s=0,a=this.m_AllPolys.length;s<a;s++)this.m_AllPolys[s]=null;this.m_AllPolys.length=0,this.m_Childs.length=0},n.PolyTree.prototype.GetFirst=function(){return this.m_Childs.length>0?this.m_Childs[0]:null},n.PolyTree.prototype.Total=function(){var s=this.m_AllPolys.length;return s>0&&this.m_Childs[0]!==this.m_AllPolys[0]&&s--,s},Di(n.PolyTree,n.PolyNode),n.Math_Abs_Int64=n.Math_Abs_Int32=n.Math_Abs_Double=function(s){return Math.abs(s)},n.Math_Max_Int32_Int32=function(s,a){return Math.max(s,a)},r.msie||r.opera||r.safari?n.Cast_Int32=function(s){return s|0}:n.Cast_Int32=function(s){return~~s},typeof Number.toInteger>"u"&&(Number.toInteger=null),r.chrome?n.Cast_Int64=function(s){return s<-2147483648||s>2147483647?s<0?Math.ceil(s):Math.floor(s):~~s}:r.firefox&&typeof Number.toInteger=="function"?n.Cast_Int64=function(s){return Number.toInteger(s)}:r.msie7||r.msie8?n.Cast_Int64=function(s){return parseInt(s,10)}:r.msie?n.Cast_Int64=function(s){return s<-2147483648||s>2147483647?s<0?Math.ceil(s):Math.floor(s):s|0}:n.Cast_Int64=function(s){return s<0?Math.ceil(s):Math.floor(s)},n.Clear=function(s){s.length=0},n.PI=3.141592653589793,n.PI2=2*3.141592653589793,n.IntPoint=function(){var s=arguments,a=s.length;if(this.X=0,this.Y=0,n.use_xyz)if(this.Z=0,a===3)this.X=s[0],this.Y=s[1],this.Z=s[2];else if(a===2)this.X=s[0],this.Y=s[1],this.Z=0;else if(a===1)if(s[0]instanceof n.DoublePoint){var h=s[0];this.X=n.Clipper.Round(h.X),this.Y=n.Clipper.Round(h.Y),this.Z=0}else{var d=s[0];typeof d.Z>"u"&&(d.Z=0),this.X=d.X,this.Y=d.Y,this.Z=d.Z}else this.X=0,this.Y=0,this.Z=0;else if(a===2)this.X=s[0],this.Y=s[1];else if(a===1)if(s[0]instanceof n.DoublePoint){var h=s[0];this.X=n.Clipper.Round(h.X),this.Y=n.Clipper.Round(h.Y)}else{var d=s[0];this.X=d.X,this.Y=d.Y}else this.X=0,this.Y=0},n.IntPoint.op_Equality=function(s,a){return s.X===a.X&&s.Y===a.Y},n.IntPoint.op_Inequality=function(s,a){return s.X!==a.X||s.Y!==a.Y},n.IntPoint0=function(){this.X=0,this.Y=0,n.use_xyz&&(this.Z=0)},n.IntPoint0.prototype=n.IntPoint.prototype,n.IntPoint1=function(s){this.X=s.X,this.Y=s.Y,n.use_xyz&&(typeof s.Z>"u"?this.Z=0:this.Z=s.Z)},n.IntPoint1.prototype=n.IntPoint.prototype,n.IntPoint1dp=function(s){this.X=n.Clipper.Round(s.X),this.Y=n.Clipper.Round(s.Y),n.use_xyz&&(this.Z=0)},n.IntPoint1dp.prototype=n.IntPoint.prototype,n.IntPoint2=function(s,a,h){this.X=s,this.Y=a,n.use_xyz&&(typeof h>"u"?this.Z=0:this.Z=h)},n.IntPoint2.prototype=n.IntPoint.prototype,n.IntRect=function(){var s=arguments,a=s.length;if(a===4)this.left=s[0],this.top=s[1],this.right=s[2],this.bottom=s[3];else if(a===1){var h=s[0];this.left=h.left,this.top=h.top,this.right=h.right,this.bottom=h.bottom}else this.left=0,this.top=0,this.right=0,this.bottom=0},n.IntRect0=function(){this.left=0,this.top=0,this.right=0,this.bottom=0},n.IntRect0.prototype=n.IntRect.prototype,n.IntRect1=function(s){this.left=s.left,this.top=s.top,this.right=s.right,this.bottom=s.bottom},n.IntRect1.prototype=n.IntRect.prototype,n.IntRect4=function(s,a,h,d){this.left=s,this.top=a,this.right=h,this.bottom=d},n.IntRect4.prototype=n.IntRect.prototype,n.ClipType={ctIntersection:0,ctUnion:1,ctDifference:2,ctXor:3},n.PolyType={ptSubject:0,ptClip:1},n.PolyFillType={pftEvenOdd:0,pftNonZero:1,pftPositive:2,pftNegative:3},n.JoinType={jtSquare:0,jtRound:1,jtMiter:2},n.EndType={etOpenSquare:0,etOpenRound:1,etOpenButt:2,etClosedLine:3,etClosedPolygon:4},n.EdgeSide={esLeft:0,esRight:1},n.Direction={dRightToLeft:0,dLeftToRight:1},n.TEdge=function(){this.Bot=new n.IntPoint0,this.Curr=new n.IntPoint0,this.Top=new n.IntPoint0,this.Delta=new n.IntPoint0,this.Dx=0,this.PolyTyp=n.PolyType.ptSubject,this.Side=n.EdgeSide.esLeft,this.WindDelta=0,this.WindCnt=0,this.WindCnt2=0,this.OutIdx=0,this.Next=null,this.Prev=null,this.NextInLML=null,this.NextInAEL=null,this.PrevInAEL=null,this.NextInSEL=null,this.PrevInSEL=null},n.IntersectNode=function(){this.Edge1=null,this.Edge2=null,this.Pt=new n.IntPoint0},n.MyIntersectNodeSort=function(){},n.MyIntersectNodeSort.Compare=function(s,a){var h=a.Pt.Y-s.Pt.Y;return h>0?1:h<0?-1:0},n.LocalMinima=function(){this.Y=0,this.LeftBound=null,this.RightBound=null,this.Next=null},n.Scanbeam=function(){this.Y=0,this.Next=null},n.Maxima=function(){this.X=0,this.Next=null,this.Prev=null},n.OutRec=function(){this.Idx=0,this.IsHole=!1,this.IsOpen=!1,this.FirstLeft=null,this.Pts=null,this.BottomPt=null,this.PolyNode=null},n.OutPt=function(){this.Idx=0,this.Pt=new n.IntPoint0,this.Next=null,this.Prev=null},n.Join=function(){this.OutPt1=null,this.OutPt2=null,this.OffPt=new n.IntPoint0},n.ClipperBase=function(){this.m_MinimaList=null,this.m_CurrentLM=null,this.m_edges=new Array,this.m_UseFullRange=!1,this.m_HasOpenPaths=!1,this.PreserveCollinear=!1,this.m_Scanbeam=null,this.m_PolyOuts=null,this.m_ActiveEdges=null},n.ClipperBase.horizontal=-9007199254740992,n.ClipperBase.Skip=-2,n.ClipperBase.Unassigned=-1,n.ClipperBase.tolerance=1e-20,n.ClipperBase.loRange=47453132,n.ClipperBase.hiRange=0xfffffffffffff,n.ClipperBase.near_zero=function(s){return s>-n.ClipperBase.tolerance&&s<n.ClipperBase.tolerance},n.ClipperBase.IsHorizontal=function(s){return s.Delta.Y===0},n.ClipperBase.prototype.PointIsVertex=function(s,a){var h=a;do{if(n.IntPoint.op_Equality(h.Pt,s))return!0;h=h.Next}while(h!==a);return!1},n.ClipperBase.prototype.PointOnLineSegment=function(s,a,h,d){return d?s.X===a.X&&s.Y===a.Y||s.X===h.X&&s.Y===h.Y||s.X>a.X==s.X<h.X&&s.Y>a.Y==s.Y<h.Y&&Qt.op_Equality(Qt.Int128Mul(s.X-a.X,h.Y-a.Y),Qt.Int128Mul(h.X-a.X,s.Y-a.Y)):s.X===a.X&&s.Y===a.Y||s.X===h.X&&s.Y===h.Y||s.X>a.X==s.X<h.X&&s.Y>a.Y==s.Y<h.Y&&(s.X-a.X)*(h.Y-a.Y)===(h.X-a.X)*(s.Y-a.Y)},n.ClipperBase.prototype.PointOnPolygon=function(s,a,h){for(var d=a;;){if(this.PointOnLineSegment(s,d.Pt,d.Next.Pt,h))return!0;if(d=d.Next,d===a)break}return!1},n.ClipperBase.prototype.SlopesEqual=n.ClipperBase.SlopesEqual=function(){var s=arguments,a=s.length,h,d,g,b,C,G,X;return a===3?(h=s[0],d=s[1],X=s[2],X?Qt.op_Equality(Qt.Int128Mul(h.Delta.Y,d.Delta.X),Qt.Int128Mul(h.Delta.X,d.Delta.Y)):n.Cast_Int64(h.Delta.Y*d.Delta.X)===n.Cast_Int64(h.Delta.X*d.Delta.Y)):a===4?(g=s[0],b=s[1],C=s[2],X=s[3],X?Qt.op_Equality(Qt.Int128Mul(g.Y-b.Y,b.X-C.X),Qt.Int128Mul(g.X-b.X,b.Y-C.Y)):n.Cast_Int64((g.Y-b.Y)*(b.X-C.X))-n.Cast_Int64((g.X-b.X)*(b.Y-C.Y))===0):(g=s[0],b=s[1],C=s[2],G=s[3],X=s[4],X?Qt.op_Equality(Qt.Int128Mul(g.Y-b.Y,C.X-G.X),Qt.Int128Mul(g.X-b.X,C.Y-G.Y)):n.Cast_Int64((g.Y-b.Y)*(C.X-G.X))-n.Cast_Int64((g.X-b.X)*(C.Y-G.Y))===0)},n.ClipperBase.SlopesEqual3=function(s,a,h){return h?Qt.op_Equality(Qt.Int128Mul(s.Delta.Y,a.Delta.X),Qt.Int128Mul(s.Delta.X,a.Delta.Y)):n.Cast_Int64(s.Delta.Y*a.Delta.X)===n.Cast_Int64(s.Delta.X*a.Delta.Y)},n.ClipperBase.SlopesEqual4=function(s,a,h,d){return d?Qt.op_Equality(Qt.Int128Mul(s.Y-a.Y,a.X-h.X),Qt.Int128Mul(s.X-a.X,a.Y-h.Y)):n.Cast_Int64((s.Y-a.Y)*(a.X-h.X))-n.Cast_Int64((s.X-a.X)*(a.Y-h.Y))===0},n.ClipperBase.SlopesEqual5=function(s,a,h,d,g){return g?Qt.op_Equality(Qt.Int128Mul(s.Y-a.Y,h.X-d.X),Qt.Int128Mul(s.X-a.X,h.Y-d.Y)):n.Cast_Int64((s.Y-a.Y)*(h.X-d.X))-n.Cast_Int64((s.X-a.X)*(h.Y-d.Y))===0},n.ClipperBase.prototype.Clear=function(){this.DisposeLocalMinimaList();for(var s=0,a=this.m_edges.length;s<a;++s){for(var h=0,d=this.m_edges[s].length;h<d;++h)this.m_edges[s][h]=null;n.Clear(this.m_edges[s])}n.Clear(this.m_edges),this.m_UseFullRange=!1,this.m_HasOpenPaths=!1},n.ClipperBase.prototype.DisposeLocalMinimaList=function(){for(;this.m_MinimaList!==null;){var s=this.m_MinimaList.Next;this.m_MinimaList=null,this.m_MinimaList=s}this.m_CurrentLM=null},n.ClipperBase.prototype.RangeTest=function(s,a){a.Value?(s.X>n.ClipperBase.hiRange||s.Y>n.ClipperBase.hiRange||-s.X>n.ClipperBase.hiRange||-s.Y>n.ClipperBase.hiRange)&&n.Error("Coordinate outside allowed range in RangeTest()."):(s.X>n.ClipperBase.loRange||s.Y>n.ClipperBase.loRange||-s.X>n.ClipperBase.loRange||-s.Y>n.ClipperBase.loRange)&&(a.Value=!0,this.RangeTest(s,a))},n.ClipperBase.prototype.InitEdge=function(s,a,h,d){s.Next=a,s.Prev=h,s.Curr.X=d.X,s.Curr.Y=d.Y,n.use_xyz&&(s.Curr.Z=d.Z),s.OutIdx=-1},n.ClipperBase.prototype.InitEdge2=function(s,a){s.Curr.Y>=s.Next.Curr.Y?(s.Bot.X=s.Curr.X,s.Bot.Y=s.Curr.Y,n.use_xyz&&(s.Bot.Z=s.Curr.Z),s.Top.X=s.Next.Curr.X,s.Top.Y=s.Next.Curr.Y,n.use_xyz&&(s.Top.Z=s.Next.Curr.Z)):(s.Top.X=s.Curr.X,s.Top.Y=s.Curr.Y,n.use_xyz&&(s.Top.Z=s.Curr.Z),s.Bot.X=s.Next.Curr.X,s.Bot.Y=s.Next.Curr.Y,n.use_xyz&&(s.Bot.Z=s.Next.Curr.Z)),this.SetDx(s),s.PolyTyp=a},n.ClipperBase.prototype.FindNextLocMin=function(s){for(var a;;){for(;n.IntPoint.op_Inequality(s.Bot,s.Prev.Bot)||n.IntPoint.op_Equality(s.Curr,s.Top);)s=s.Next;if(s.Dx!==n.ClipperBase.horizontal&&s.Prev.Dx!==n.ClipperBase.horizontal)break;for(;s.Prev.Dx===n.ClipperBase.horizontal;)s=s.Prev;for(a=s;s.Dx===n.ClipperBase.horizontal;)s=s.Next;if(s.Top.Y!==s.Prev.Bot.Y){a.Prev.Bot.X<s.Bot.X&&(s=a);break}}return s},n.ClipperBase.prototype.ProcessBound=function(s,a){var h,d=s,g;if(d.OutIdx===n.ClipperBase.Skip){if(s=d,a){for(;s.Top.Y===s.Next.Bot.Y;)s=s.Next;for(;s!==d&&s.Dx===n.ClipperBase.horizontal;)s=s.Prev}else{for(;s.Top.Y===s.Prev.Bot.Y;)s=s.Prev;for(;s!==d&&s.Dx===n.ClipperBase.horizontal;)s=s.Next}if(s===d)a?d=s.Next:d=s.Prev;else{a?s=d.Next:s=d.Prev;var b=new n.LocalMinima;b.Next=null,b.Y=s.Bot.Y,b.LeftBound=null,b.RightBound=s,s.WindDelta=0,d=this.ProcessBound(s,a),this.InsertLocalMinima(b)}return d}if(s.Dx===n.ClipperBase.horizontal&&(a?h=s.Prev:h=s.Next,h.Dx===n.ClipperBase.horizontal?h.Bot.X!==s.Bot.X&&h.Top.X!==s.Bot.X&&this.ReverseHorizontal(s):h.Bot.X!==s.Bot.X&&this.ReverseHorizontal(s)),h=s,a){for(;d.Top.Y===d.Next.Bot.Y&&d.Next.OutIdx!==n.ClipperBase.Skip;)d=d.Next;if(d.Dx===n.ClipperBase.horizontal&&d.Next.OutIdx!==n.ClipperBase.Skip){for(g=d;g.Prev.Dx===n.ClipperBase.horizontal;)g=g.Prev;g.Prev.Top.X>d.Next.Top.X&&(d=g.Prev)}for(;s!==d;)s.NextInLML=s.Next,s.Dx===n.ClipperBase.horizontal&&s!==h&&s.Bot.X!==s.Prev.Top.X&&this.ReverseHorizontal(s),s=s.Next;s.Dx===n.ClipperBase.horizontal&&s!==h&&s.Bot.X!==s.Prev.Top.X&&this.ReverseHorizontal(s),d=d.Next}else{for(;d.Top.Y===d.Prev.Bot.Y&&d.Prev.OutIdx!==n.ClipperBase.Skip;)d=d.Prev;if(d.Dx===n.ClipperBase.horizontal&&d.Prev.OutIdx!==n.ClipperBase.Skip){for(g=d;g.Next.Dx===n.ClipperBase.horizontal;)g=g.Next;(g.Next.Top.X===d.Prev.Top.X||g.Next.Top.X>d.Prev.Top.X)&&(d=g.Next)}for(;s!==d;)s.NextInLML=s.Prev,s.Dx===n.ClipperBase.horizontal&&s!==h&&s.Bot.X!==s.Next.Top.X&&this.ReverseHorizontal(s),s=s.Prev;s.Dx===n.ClipperBase.horizontal&&s!==h&&s.Bot.X!==s.Next.Top.X&&this.ReverseHorizontal(s),d=d.Prev}return d},n.ClipperBase.prototype.AddPath=function(s,a,h){n.use_lines?!h&&a===n.PolyType.ptClip&&n.Error("AddPath: Open paths must be subject."):h||n.Error("AddPath: Open paths have been disabled.");var d=s.length-1;if(h)for(;d>0&&n.IntPoint.op_Equality(s[d],s[0]);)--d;for(;d>0&&n.IntPoint.op_Equality(s[d],s[d-1]);)--d;if(h&&d<2||!h&&d<1)return!1;for(var g=new Array,b=0;b<=d;b++)g.push(new n.TEdge);var C=!0;g[1].Curr.X=s[1].X,g[1].Curr.Y=s[1].Y,n.use_xyz&&(g[1].Curr.Z=s[1].Z);var G={Value:this.m_UseFullRange};this.RangeTest(s[0],G),this.m_UseFullRange=G.Value,G.Value=this.m_UseFullRange,this.RangeTest(s[d],G),this.m_UseFullRange=G.Value,this.InitEdge(g[0],g[1],g[d],s[0]),this.InitEdge(g[d],g[0],g[d-1],s[d]);for(var b=d-1;b>=1;--b)G.Value=this.m_UseFullRange,this.RangeTest(s[b],G),this.m_UseFullRange=G.Value,this.InitEdge(g[b],g[b+1],g[b-1],s[b]);for(var X=g[0],it=X,xt=X;;){if(it.Curr===it.Next.Curr&&(h||it.Next!==X)){if(it===it.Next)break;it===X&&(X=it.Next),it=this.RemoveEdge(it),xt=it;continue}if(it.Prev===it.Next)break;if(h&&n.ClipperBase.SlopesEqual4(it.Prev.Curr,it.Curr,it.Next.Curr,this.m_UseFullRange)&&(!this.PreserveCollinear||!this.Pt2IsBetweenPt1AndPt3(it.Prev.Curr,it.Curr,it.Next.Curr))){it===X&&(X=it.Next),it=this.RemoveEdge(it),it=it.Prev,xt=it;continue}if(it=it.Next,it===xt||!h&&it.Next===X)break}if(!h&&it===it.Next||h&&it.Prev===it.Next)return!1;h||(this.m_HasOpenPaths=!0,X.Prev.OutIdx=n.ClipperBase.Skip),it=X;do this.InitEdge2(it,a),it=it.Next,C&&it.Curr.Y!==X.Curr.Y&&(C=!1);while(it!==X);if(C){if(h)return!1;it.Prev.OutIdx=n.ClipperBase.Skip;var pt=new n.LocalMinima;for(pt.Next=null,pt.Y=it.Bot.Y,pt.LeftBound=null,pt.RightBound=it,pt.RightBound.Side=n.EdgeSide.esRight,pt.RightBound.WindDelta=0;it.Bot.X!==it.Prev.Top.X&&this.ReverseHorizontal(it),it.Next.OutIdx!==n.ClipperBase.Skip;)it.NextInLML=it.Next,it=it.Next;return this.InsertLocalMinima(pt),this.m_edges.push(g),!0}this.m_edges.push(g);var Ot,Kt=null;for(n.IntPoint.op_Equality(it.Prev.Bot,it.Prev.Top)&&(it=it.Next);it=this.FindNextLocMin(it),it!==Kt;){Kt===null&&(Kt=it);var pt=new n.LocalMinima;pt.Next=null,pt.Y=it.Bot.Y,it.Dx<it.Prev.Dx?(pt.LeftBound=it.Prev,pt.RightBound=it,Ot=!1):(pt.LeftBound=it,pt.RightBound=it.Prev,Ot=!0),pt.LeftBound.Side=n.EdgeSide.esLeft,pt.RightBound.Side=n.EdgeSide.esRight,h?pt.LeftBound.Next===pt.RightBound?pt.LeftBound.WindDelta=-1:pt.LeftBound.WindDelta=1:pt.LeftBound.WindDelta=0,pt.RightBound.WindDelta=-pt.LeftBound.WindDelta,it=this.ProcessBound(pt.LeftBound,Ot),it.OutIdx===n.ClipperBase.Skip&&(it=this.ProcessBound(it,Ot));var le=this.ProcessBound(pt.RightBound,!Ot);le.OutIdx===n.ClipperBase.Skip&&(le=this.ProcessBound(le,!Ot)),pt.LeftBound.OutIdx===n.ClipperBase.Skip?pt.LeftBound=null:pt.RightBound.OutIdx===n.ClipperBase.Skip&&(pt.RightBound=null),this.InsertLocalMinima(pt),Ot||(it=le)}return!0},n.ClipperBase.prototype.AddPaths=function(s,a,h){for(var d=!1,g=0,b=s.length;g<b;++g)this.AddPath(s[g],a,h)&&(d=!0);return d},n.ClipperBase.prototype.Pt2IsBetweenPt1AndPt3=function(s,a,h){return n.IntPoint.op_Equality(s,h)||n.IntPoint.op_Equality(s,a)||n.IntPoint.op_Equality(h,a)?!1:s.X!==h.X?a.X>s.X==a.X<h.X:a.Y>s.Y==a.Y<h.Y},n.ClipperBase.prototype.RemoveEdge=function(s){s.Prev.Next=s.Next,s.Next.Prev=s.Prev;var a=s.Next;return s.Prev=null,a},n.ClipperBase.prototype.SetDx=function(s){s.Delta.X=s.Top.X-s.Bot.X,s.Delta.Y=s.Top.Y-s.Bot.Y,s.Delta.Y===0?s.Dx=n.ClipperBase.horizontal:s.Dx=s.Delta.X/s.Delta.Y},n.ClipperBase.prototype.InsertLocalMinima=function(s){if(this.m_MinimaList===null)this.m_MinimaList=s;else if(s.Y>=this.m_MinimaList.Y)s.Next=this.m_MinimaList,this.m_MinimaList=s;else{for(var a=this.m_MinimaList;a.Next!==null&&s.Y<a.Next.Y;)a=a.Next;s.Next=a.Next,a.Next=s}},n.ClipperBase.prototype.PopLocalMinima=function(s,a){return a.v=this.m_CurrentLM,this.m_CurrentLM!==null&&this.m_CurrentLM.Y===s?(this.m_CurrentLM=this.m_CurrentLM.Next,!0):!1},n.ClipperBase.prototype.ReverseHorizontal=function(s){var a=s.Top.X;s.Top.X=s.Bot.X,s.Bot.X=a,n.use_xyz&&(a=s.Top.Z,s.Top.Z=s.Bot.Z,s.Bot.Z=a)},n.ClipperBase.prototype.Reset=function(){if(this.m_CurrentLM=this.m_MinimaList,this.m_CurrentLM!==null){this.m_Scanbeam=null;for(var s=this.m_MinimaList;s!==null;){this.InsertScanbeam(s.Y);var a=s.LeftBound;a!==null&&(a.Curr.X=a.Bot.X,a.Curr.Y=a.Bot.Y,n.use_xyz&&(a.Curr.Z=a.Bot.Z),a.OutIdx=n.ClipperBase.Unassigned),a=s.RightBound,a!==null&&(a.Curr.X=a.Bot.X,a.Curr.Y=a.Bot.Y,n.use_xyz&&(a.Curr.Z=a.Bot.Z),a.OutIdx=n.ClipperBase.Unassigned),s=s.Next}this.m_ActiveEdges=null}},n.ClipperBase.prototype.InsertScanbeam=function(s){if(this.m_Scanbeam===null)this.m_Scanbeam=new n.Scanbeam,this.m_Scanbeam.Next=null,this.m_Scanbeam.Y=s;else if(s>this.m_Scanbeam.Y){var a=new n.Scanbeam;a.Y=s,a.Next=this.m_Scanbeam,this.m_Scanbeam=a}else{for(var h=this.m_Scanbeam;h.Next!==null&&s<=h.Next.Y;)h=h.Next;if(s===h.Y)return;var d=new n.Scanbeam;d.Y=s,d.Next=h.Next,h.Next=d}},n.ClipperBase.prototype.PopScanbeam=function(s){return this.m_Scanbeam===null?(s.v=0,!1):(s.v=this.m_Scanbeam.Y,this.m_Scanbeam=this.m_Scanbeam.Next,!0)},n.ClipperBase.prototype.LocalMinimaPending=function(){return this.m_CurrentLM!==null},n.ClipperBase.prototype.CreateOutRec=function(){var s=new n.OutRec;return s.Idx=n.ClipperBase.Unassigned,s.IsHole=!1,s.IsOpen=!1,s.FirstLeft=null,s.Pts=null,s.BottomPt=null,s.PolyNode=null,this.m_PolyOuts.push(s),s.Idx=this.m_PolyOuts.length-1,s},n.ClipperBase.prototype.DisposeOutRec=function(s){var a=this.m_PolyOuts[s];a.Pts=null,a=null,this.m_PolyOuts[s]=null},n.ClipperBase.prototype.UpdateEdgeIntoAEL=function(s){s.NextInLML===null&&n.Error("UpdateEdgeIntoAEL: invalid call");var a=s.PrevInAEL,h=s.NextInAEL;return s.NextInLML.OutIdx=s.OutIdx,a!==null?a.NextInAEL=s.NextInLML:this.m_ActiveEdges=s.NextInLML,h!==null&&(h.PrevInAEL=s.NextInLML),s.NextInLML.Side=s.Side,s.NextInLML.WindDelta=s.WindDelta,s.NextInLML.WindCnt=s.WindCnt,s.NextInLML.WindCnt2=s.WindCnt2,s=s.NextInLML,s.Curr.X=s.Bot.X,s.Curr.Y=s.Bot.Y,s.PrevInAEL=a,s.NextInAEL=h,n.ClipperBase.IsHorizontal(s)||this.InsertScanbeam(s.Top.Y),s},n.ClipperBase.prototype.SwapPositionsInAEL=function(s,a){if(!(s.NextInAEL===s.PrevInAEL||a.NextInAEL===a.PrevInAEL)){if(s.NextInAEL===a){var h=a.NextInAEL;h!==null&&(h.PrevInAEL=s);var d=s.PrevInAEL;d!==null&&(d.NextInAEL=a),a.PrevInAEL=d,a.NextInAEL=s,s.PrevInAEL=a,s.NextInAEL=h}else if(a.NextInAEL===s){var g=s.NextInAEL;g!==null&&(g.PrevInAEL=a);var b=a.PrevInAEL;b!==null&&(b.NextInAEL=s),s.PrevInAEL=b,s.NextInAEL=a,a.PrevInAEL=s,a.NextInAEL=g}else{var C=s.NextInAEL,G=s.PrevInAEL;s.NextInAEL=a.NextInAEL,s.NextInAEL!==null&&(s.NextInAEL.PrevInAEL=s),s.PrevInAEL=a.PrevInAEL,s.PrevInAEL!==null&&(s.PrevInAEL.NextInAEL=s),a.NextInAEL=C,a.NextInAEL!==null&&(a.NextInAEL.PrevInAEL=a),a.PrevInAEL=G,a.PrevInAEL!==null&&(a.PrevInAEL.NextInAEL=a)}s.PrevInAEL===null?this.m_ActiveEdges=s:a.PrevInAEL===null&&(this.m_ActiveEdges=a)}},n.ClipperBase.prototype.DeleteFromAEL=function(s){var a=s.PrevInAEL,h=s.NextInAEL;a===null&&h===null&&s!==this.m_ActiveEdges||(a!==null?a.NextInAEL=h:this.m_ActiveEdges=h,h!==null&&(h.PrevInAEL=a),s.NextInAEL=null,s.PrevInAEL=null)},n.Clipper=function(s){typeof s>"u"&&(s=0),this.m_PolyOuts=null,this.m_ClipType=n.ClipType.ctIntersection,this.m_Scanbeam=null,this.m_Maxima=null,this.m_ActiveEdges=null,this.m_SortedEdges=null,this.m_IntersectList=null,this.m_IntersectNodeComparer=null,this.m_ExecuteLocked=!1,this.m_ClipFillType=n.PolyFillType.pftEvenOdd,this.m_SubjFillType=n.PolyFillType.pftEvenOdd,this.m_Joins=null,this.m_GhostJoins=null,this.m_UsingPolyTree=!1,this.ReverseSolution=!1,this.StrictlySimple=!1,n.ClipperBase.call(this),this.m_Scanbeam=null,this.m_Maxima=null,this.m_ActiveEdges=null,this.m_SortedEdges=null,this.m_IntersectList=new Array,this.m_IntersectNodeComparer=n.MyIntersectNodeSort.Compare,this.m_ExecuteLocked=!1,this.m_UsingPolyTree=!1,this.m_PolyOuts=new Array,this.m_Joins=new Array,this.m_GhostJoins=new Array,this.ReverseSolution=(1&s)!==0,this.StrictlySimple=(2&s)!==0,this.PreserveCollinear=(4&s)!==0,n.use_xyz&&(this.ZFillFunction=null)},n.Clipper.ioReverseSolution=1,n.Clipper.ioStrictlySimple=2,n.Clipper.ioPreserveCollinear=4,n.Clipper.prototype.Clear=function(){this.m_edges.length!==0&&(this.DisposeAllPolyPts(),n.ClipperBase.prototype.Clear.call(this))},n.Clipper.prototype.InsertMaxima=function(s){var a=new n.Maxima;if(a.X=s,this.m_Maxima===null)this.m_Maxima=a,this.m_Maxima.Next=null,this.m_Maxima.Prev=null;else if(s<this.m_Maxima.X)a.Next=this.m_Maxima,a.Prev=null,this.m_Maxima=a;else{for(var h=this.m_Maxima;h.Next!==null&&s>=h.Next.X;)h=h.Next;if(s===h.X)return;a.Next=h.Next,a.Prev=h,h.Next!==null&&(h.Next.Prev=a),h.Next=a}},n.Clipper.prototype.Execute=function(){var s=arguments,a=s.length,h=s[1]instanceof n.PolyTree;if(a===4&&!h){var d=s[0],g=s[1],b=s[2],C=s[3];if(this.m_ExecuteLocked)return!1;this.m_HasOpenPaths&&n.Error("Error: PolyTree struct is needed for open path clipping."),this.m_ExecuteLocked=!0,n.Clear(g),this.m_SubjFillType=b,this.m_ClipFillType=C,this.m_ClipType=d,this.m_UsingPolyTree=!1;try{var G=this.ExecuteInternal();G&&this.BuildResult(g)}finally{this.DisposeAllPolyPts(),this.m_ExecuteLocked=!1}return G}else if(a===4&&h){var d=s[0],X=s[1],b=s[2],C=s[3];if(this.m_ExecuteLocked)return!1;this.m_ExecuteLocked=!0,this.m_SubjFillType=b,this.m_ClipFillType=C,this.m_ClipType=d,this.m_UsingPolyTree=!0;try{var G=this.ExecuteInternal();G&&this.BuildResult2(X)}finally{this.DisposeAllPolyPts(),this.m_ExecuteLocked=!1}return G}else if(a===2&&!h){var d=s[0],g=s[1];return this.Execute(d,g,n.PolyFillType.pftEvenOdd,n.PolyFillType.pftEvenOdd)}else if(a===2&&h){var d=s[0],X=s[1];return this.Execute(d,X,n.PolyFillType.pftEvenOdd,n.PolyFillType.pftEvenOdd)}},n.Clipper.prototype.FixHoleLinkage=function(s){if(!(s.FirstLeft===null||s.IsHole!==s.FirstLeft.IsHole&&s.FirstLeft.Pts!==null)){for(var a=s.FirstLeft;a!==null&&(a.IsHole===s.IsHole||a.Pts===null);)a=a.FirstLeft;s.FirstLeft=a}},n.Clipper.prototype.ExecuteInternal=function(){try{this.Reset(),this.m_SortedEdges=null,this.m_Maxima=null;var s={},a={};if(!this.PopScanbeam(s))return!1;for(this.InsertLocalMinimaIntoAEL(s.v);this.PopScanbeam(a)||this.LocalMinimaPending();){if(this.ProcessHorizontals(),this.m_GhostJoins.length=0,!this.ProcessIntersections(a.v))return!1;this.ProcessEdgesAtTopOfScanbeam(a.v),s.v=a.v,this.InsertLocalMinimaIntoAEL(s.v)}var h,d,g;for(d=0,g=this.m_PolyOuts.length;d<g;d++)h=this.m_PolyOuts[d],!(h.Pts===null||h.IsOpen)&&(h.IsHole^this.ReverseSolution)==this.Area$1(h)>0&&this.ReversePolyPtLinks(h.Pts);for(this.JoinCommonEdges(),d=0,g=this.m_PolyOuts.length;d<g;d++)h=this.m_PolyOuts[d],h.Pts!==null&&(h.IsOpen?this.FixupOutPolyline(h):this.FixupOutPolygon(h));return this.StrictlySimple&&this.DoSimplePolygons(),!0}finally{this.m_Joins.length=0,this.m_GhostJoins.length=0}},n.Clipper.prototype.DisposeAllPolyPts=function(){for(var s=0,a=this.m_PolyOuts.length;s<a;++s)this.DisposeOutRec(s);n.Clear(this.m_PolyOuts)},n.Clipper.prototype.AddJoin=function(s,a,h){var d=new n.Join;d.OutPt1=s,d.OutPt2=a,d.OffPt.X=h.X,d.OffPt.Y=h.Y,n.use_xyz&&(d.OffPt.Z=h.Z),this.m_Joins.push(d)},n.Clipper.prototype.AddGhostJoin=function(s,a){var h=new n.Join;h.OutPt1=s,h.OffPt.X=a.X,h.OffPt.Y=a.Y,n.use_xyz&&(h.OffPt.Z=a.Z),this.m_GhostJoins.push(h)},n.Clipper.prototype.SetZ=function(s,a,h){if(this.ZFillFunction!==null){if(s.Z!==0||this.ZFillFunction===null)return;n.IntPoint.op_Equality(s,a.Bot)?s.Z=a.Bot.Z:n.IntPoint.op_Equality(s,a.Top)?s.Z=a.Top.Z:n.IntPoint.op_Equality(s,h.Bot)?s.Z=h.Bot.Z:n.IntPoint.op_Equality(s,h.Top)?s.Z=h.Top.Z:this.ZFillFunction(a.Bot,a.Top,h.Bot,h.Top,s)}},n.Clipper.prototype.InsertLocalMinimaIntoAEL=function(s){for(var a={},h,d;this.PopLocalMinima(s,a);){h=a.v.LeftBound,d=a.v.RightBound;var g=null;if(h===null?(this.InsertEdgeIntoAEL(d,null),this.SetWindingCount(d),this.IsContributing(d)&&(g=this.AddOutPt(d,d.Bot))):d===null?(this.InsertEdgeIntoAEL(h,null),this.SetWindingCount(h),this.IsContributing(h)&&(g=this.AddOutPt(h,h.Bot)),this.InsertScanbeam(h.Top.Y)):(this.InsertEdgeIntoAEL(h,null),this.InsertEdgeIntoAEL(d,h),this.SetWindingCount(h),d.WindCnt=h.WindCnt,d.WindCnt2=h.WindCnt2,this.IsContributing(h)&&(g=this.AddLocalMinPoly(h,d,h.Bot)),this.InsertScanbeam(h.Top.Y)),d!==null&&(n.ClipperBase.IsHorizontal(d)?(d.NextInLML!==null&&this.InsertScanbeam(d.NextInLML.Top.Y),this.AddEdgeToSEL(d)):this.InsertScanbeam(d.Top.Y)),!(h===null||d===null)){if(g!==null&&n.ClipperBase.IsHorizontal(d)&&this.m_GhostJoins.length>0&&d.WindDelta!==0)for(var b=0,C=this.m_GhostJoins.length;b<C;b++){var G=this.m_GhostJoins[b];this.HorzSegmentsOverlap(G.OutPt1.Pt.X,G.OffPt.X,d.Bot.X,d.Top.X)&&this.AddJoin(G.OutPt1,g,G.OffPt)}if(h.OutIdx>=0&&h.PrevInAEL!==null&&h.PrevInAEL.Curr.X===h.Bot.X&&h.PrevInAEL.OutIdx>=0&&n.ClipperBase.SlopesEqual5(h.PrevInAEL.Curr,h.PrevInAEL.Top,h.Curr,h.Top,this.m_UseFullRange)&&h.WindDelta!==0&&h.PrevInAEL.WindDelta!==0){var X=this.AddOutPt(h.PrevInAEL,h.Bot);this.AddJoin(g,X,h.Top)}if(h.NextInAEL!==d){if(d.OutIdx>=0&&d.PrevInAEL.OutIdx>=0&&n.ClipperBase.SlopesEqual5(d.PrevInAEL.Curr,d.PrevInAEL.Top,d.Curr,d.Top,this.m_UseFullRange)&&d.WindDelta!==0&&d.PrevInAEL.WindDelta!==0){var X=this.AddOutPt(d.PrevInAEL,d.Bot);this.AddJoin(g,X,d.Top)}var it=h.NextInAEL;if(it!==null)for(;it!==d;)this.IntersectEdges(d,it,h.Curr),it=it.NextInAEL}}}},n.Clipper.prototype.InsertEdgeIntoAEL=function(s,a){if(this.m_ActiveEdges===null)s.PrevInAEL=null,s.NextInAEL=null,this.m_ActiveEdges=s;else if(a===null&&this.E2InsertsBeforeE1(this.m_ActiveEdges,s))s.PrevInAEL=null,s.NextInAEL=this.m_ActiveEdges,this.m_ActiveEdges.PrevInAEL=s,this.m_ActiveEdges=s;else{for(a===null&&(a=this.m_ActiveEdges);a.NextInAEL!==null&&!this.E2InsertsBeforeE1(a.NextInAEL,s);)a=a.NextInAEL;s.NextInAEL=a.NextInAEL,a.NextInAEL!==null&&(a.NextInAEL.PrevInAEL=s),s.PrevInAEL=a,a.NextInAEL=s}},n.Clipper.prototype.E2InsertsBeforeE1=function(s,a){return a.Curr.X===s.Curr.X?a.Top.Y>s.Top.Y?a.Top.X<n.Clipper.TopX(s,a.Top.Y):s.Top.X>n.Clipper.TopX(a,s.Top.Y):a.Curr.X<s.Curr.X},n.Clipper.prototype.IsEvenOddFillType=function(s){return s.PolyTyp===n.PolyType.ptSubject?this.m_SubjFillType===n.PolyFillType.pftEvenOdd:this.m_ClipFillType===n.PolyFillType.pftEvenOdd},n.Clipper.prototype.IsEvenOddAltFillType=function(s){return s.PolyTyp===n.PolyType.ptSubject?this.m_ClipFillType===n.PolyFillType.pftEvenOdd:this.m_SubjFillType===n.PolyFillType.pftEvenOdd},n.Clipper.prototype.IsContributing=function(s){var a,h;switch(s.PolyTyp===n.PolyType.ptSubject?(a=this.m_SubjFillType,h=this.m_ClipFillType):(a=this.m_ClipFillType,h=this.m_SubjFillType),a){case n.PolyFillType.pftEvenOdd:if(s.WindDelta===0&&s.WindCnt!==1)return!1;break;case n.PolyFillType.pftNonZero:if(Math.abs(s.WindCnt)!==1)return!1;break;case n.PolyFillType.pftPositive:if(s.WindCnt!==1)return!1;break;default:if(s.WindCnt!==-1)return!1;break}switch(this.m_ClipType){case n.ClipType.ctIntersection:switch(h){case n.PolyFillType.pftEvenOdd:case n.PolyFillType.pftNonZero:return s.WindCnt2!==0;case n.PolyFillType.pftPositive:return s.WindCnt2>0;default:return s.WindCnt2<0}case n.ClipType.ctUnion:switch(h){case n.PolyFillType.pftEvenOdd:case n.PolyFillType.pftNonZero:return s.WindCnt2===0;case n.PolyFillType.pftPositive:return s.WindCnt2<=0;default:return s.WindCnt2>=0}case n.ClipType.ctDifference:if(s.PolyTyp===n.PolyType.ptSubject)switch(h){case n.PolyFillType.pftEvenOdd:case n.PolyFillType.pftNonZero:return s.WindCnt2===0;case n.PolyFillType.pftPositive:return s.WindCnt2<=0;default:return s.WindCnt2>=0}else switch(h){case n.PolyFillType.pftEvenOdd:case n.PolyFillType.pftNonZero:return s.WindCnt2!==0;case n.PolyFillType.pftPositive:return s.WindCnt2>0;default:return s.WindCnt2<0}case n.ClipType.ctXor:if(s.WindDelta===0)switch(h){case n.PolyFillType.pftEvenOdd:case n.PolyFillType.pftNonZero:return s.WindCnt2===0;case n.PolyFillType.pftPositive:return s.WindCnt2<=0;default:return s.WindCnt2>=0}else return!0}return!0},n.Clipper.prototype.SetWindingCount=function(s){for(var a=s.PrevInAEL;a!==null&&(a.PolyTyp!==s.PolyTyp||a.WindDelta===0);)a=a.PrevInAEL;if(a===null){var h=s.PolyTyp===n.PolyType.ptSubject?this.m_SubjFillType:this.m_ClipFillType;s.WindDelta===0?s.WindCnt=h===n.PolyFillType.pftNegative?-1:1:s.WindCnt=s.WindDelta,s.WindCnt2=0,a=this.m_ActiveEdges}else if(s.WindDelta===0&&this.m_ClipType!==n.ClipType.ctUnion)s.WindCnt=1,s.WindCnt2=a.WindCnt2,a=a.NextInAEL;else if(this.IsEvenOddFillType(s)){if(s.WindDelta===0){for(var d=!0,g=a.PrevInAEL;g!==null;)g.PolyTyp===a.PolyTyp&&g.WindDelta!==0&&(d=!d),g=g.PrevInAEL;s.WindCnt=d?0:1}else s.WindCnt=s.WindDelta;s.WindCnt2=a.WindCnt2,a=a.NextInAEL}else a.WindCnt*a.WindDelta<0?Math.abs(a.WindCnt)>1?a.WindDelta*s.WindDelta<0?s.WindCnt=a.WindCnt:s.WindCnt=a.WindCnt+s.WindDelta:s.WindCnt=s.WindDelta===0?1:s.WindDelta:s.WindDelta===0?s.WindCnt=a.WindCnt<0?a.WindCnt-1:a.WindCnt+1:a.WindDelta*s.WindDelta<0?s.WindCnt=a.WindCnt:s.WindCnt=a.WindCnt+s.WindDelta,s.WindCnt2=a.WindCnt2,a=a.NextInAEL;if(this.IsEvenOddAltFillType(s))for(;a!==s;)a.WindDelta!==0&&(s.WindCnt2=s.WindCnt2===0?1:0),a=a.NextInAEL;else for(;a!==s;)s.WindCnt2+=a.WindDelta,a=a.NextInAEL},n.Clipper.prototype.AddEdgeToSEL=function(s){this.m_SortedEdges===null?(this.m_SortedEdges=s,s.PrevInSEL=null,s.NextInSEL=null):(s.NextInSEL=this.m_SortedEdges,s.PrevInSEL=null,this.m_SortedEdges.PrevInSEL=s,this.m_SortedEdges=s)},n.Clipper.prototype.PopEdgeFromSEL=function(s){if(s.v=this.m_SortedEdges,s.v===null)return!1;var a=s.v;return this.m_SortedEdges=s.v.NextInSEL,this.m_SortedEdges!==null&&(this.m_SortedEdges.PrevInSEL=null),a.NextInSEL=null,a.PrevInSEL=null,!0},n.Clipper.prototype.CopyAELToSEL=function(){var s=this.m_ActiveEdges;for(this.m_SortedEdges=s;s!==null;)s.PrevInSEL=s.PrevInAEL,s.NextInSEL=s.NextInAEL,s=s.NextInAEL},n.Clipper.prototype.SwapPositionsInSEL=function(s,a){if(!(s.NextInSEL===null&&s.PrevInSEL===null)&&!(a.NextInSEL===null&&a.PrevInSEL===null)){if(s.NextInSEL===a){var h=a.NextInSEL;h!==null&&(h.PrevInSEL=s);var d=s.PrevInSEL;d!==null&&(d.NextInSEL=a),a.PrevInSEL=d,a.NextInSEL=s,s.PrevInSEL=a,s.NextInSEL=h}else if(a.NextInSEL===s){var h=s.NextInSEL;h!==null&&(h.PrevInSEL=a);var d=a.PrevInSEL;d!==null&&(d.NextInSEL=s),s.PrevInSEL=d,s.NextInSEL=a,a.PrevInSEL=s,a.NextInSEL=h}else{var h=s.NextInSEL,d=s.PrevInSEL;s.NextInSEL=a.NextInSEL,s.NextInSEL!==null&&(s.NextInSEL.PrevInSEL=s),s.PrevInSEL=a.PrevInSEL,s.PrevInSEL!==null&&(s.PrevInSEL.NextInSEL=s),a.NextInSEL=h,a.NextInSEL!==null&&(a.NextInSEL.PrevInSEL=a),a.PrevInSEL=d,a.PrevInSEL!==null&&(a.PrevInSEL.NextInSEL=a)}s.PrevInSEL===null?this.m_SortedEdges=s:a.PrevInSEL===null&&(this.m_SortedEdges=a)}},n.Clipper.prototype.AddLocalMaxPoly=function(s,a,h){this.AddOutPt(s,h),a.WindDelta===0&&this.AddOutPt(a,h),s.OutIdx===a.OutIdx?(s.OutIdx=-1,a.OutIdx=-1):s.OutIdx<a.OutIdx?this.AppendPolygon(s,a):this.AppendPolygon(a,s)},n.Clipper.prototype.AddLocalMinPoly=function(s,a,h){var d,g,b;if(n.ClipperBase.IsHorizontal(a)||s.Dx>a.Dx?(d=this.AddOutPt(s,h),a.OutIdx=s.OutIdx,s.Side=n.EdgeSide.esLeft,a.Side=n.EdgeSide.esRight,g=s,g.PrevInAEL===a?b=a.PrevInAEL:b=g.PrevInAEL):(d=this.AddOutPt(a,h),s.OutIdx=a.OutIdx,s.Side=n.EdgeSide.esRight,a.Side=n.EdgeSide.esLeft,g=a,g.PrevInAEL===s?b=s.PrevInAEL:b=g.PrevInAEL),b!==null&&b.OutIdx>=0&&b.Top.Y<h.Y&&g.Top.Y<h.Y){var C=n.Clipper.TopX(b,h.Y),G=n.Clipper.TopX(g,h.Y);if(C===G&&g.WindDelta!==0&&b.WindDelta!==0&&n.ClipperBase.SlopesEqual5(new n.IntPoint2(C,h.Y),b.Top,new n.IntPoint2(G,h.Y),g.Top,this.m_UseFullRange)){var X=this.AddOutPt(b,h);this.AddJoin(d,X,g.Top)}}return d},n.Clipper.prototype.AddOutPt=function(s,a){if(s.OutIdx<0){var h=this.CreateOutRec();h.IsOpen=s.WindDelta===0;var d=new n.OutPt;return h.Pts=d,d.Idx=h.Idx,d.Pt.X=a.X,d.Pt.Y=a.Y,n.use_xyz&&(d.Pt.Z=a.Z),d.Next=d,d.Prev=d,h.IsOpen||this.SetHoleState(s,h),s.OutIdx=h.Idx,d}else{var h=this.m_PolyOuts[s.OutIdx],g=h.Pts,b=s.Side===n.EdgeSide.esLeft;if(b&&n.IntPoint.op_Equality(a,g.Pt))return g;if(!b&&n.IntPoint.op_Equality(a,g.Prev.Pt))return g.Prev;var d=new n.OutPt;return d.Idx=h.Idx,d.Pt.X=a.X,d.Pt.Y=a.Y,n.use_xyz&&(d.Pt.Z=a.Z),d.Next=g,d.Prev=g.Prev,d.Prev.Next=d,g.Prev=d,b&&(h.Pts=d),d}},n.Clipper.prototype.GetLastOutPt=function(s){var a=this.m_PolyOuts[s.OutIdx];return s.Side===n.EdgeSide.esLeft?a.Pts:a.Pts.Prev},n.Clipper.prototype.SwapPoints=function(s,a){var h=new n.IntPoint1(s.Value);s.Value.X=a.Value.X,s.Value.Y=a.Value.Y,n.use_xyz&&(s.Value.Z=a.Value.Z),a.Value.X=h.X,a.Value.Y=h.Y,n.use_xyz&&(a.Value.Z=h.Z)},n.Clipper.prototype.HorzSegmentsOverlap=function(s,a,h,d){var g;return s>a&&(g=s,s=a,a=g),h>d&&(g=h,h=d,d=g),s<d&&h<a},n.Clipper.prototype.SetHoleState=function(s,a){for(var h=s.PrevInAEL,d=null;h!==null;)h.OutIdx>=0&&h.WindDelta!==0&&(d===null?d=h:d.OutIdx===h.OutIdx&&(d=null)),h=h.PrevInAEL;d===null?(a.FirstLeft=null,a.IsHole=!1):(a.FirstLeft=this.m_PolyOuts[d.OutIdx],a.IsHole=!a.FirstLeft.IsHole)},n.Clipper.prototype.GetDx=function(s,a){return s.Y===a.Y?n.ClipperBase.horizontal:(a.X-s.X)/(a.Y-s.Y)},n.Clipper.prototype.FirstIsBottomPt=function(s,a){for(var h=s.Prev;n.IntPoint.op_Equality(h.Pt,s.Pt)&&h!==s;)h=h.Prev;var d=Math.abs(this.GetDx(s.Pt,h.Pt));for(h=s.Next;n.IntPoint.op_Equality(h.Pt,s.Pt)&&h!==s;)h=h.Next;var g=Math.abs(this.GetDx(s.Pt,h.Pt));for(h=a.Prev;n.IntPoint.op_Equality(h.Pt,a.Pt)&&h!==a;)h=h.Prev;var b=Math.abs(this.GetDx(a.Pt,h.Pt));for(h=a.Next;n.IntPoint.op_Equality(h.Pt,a.Pt)&&h!==a;)h=h.Next;var C=Math.abs(this.GetDx(a.Pt,h.Pt));return Math.max(d,g)===Math.max(b,C)&&Math.min(d,g)===Math.min(b,C)?this.Area(s)>0:d>=b&&d>=C||g>=b&&g>=C},n.Clipper.prototype.GetBottomPt=function(s){for(var a=null,h=s.Next;h!==s;)h.Pt.Y>s.Pt.Y?(s=h,a=null):h.Pt.Y===s.Pt.Y&&h.Pt.X<=s.Pt.X&&(h.Pt.X<s.Pt.X?(a=null,s=h):h.Next!==s&&h.Prev!==s&&(a=h)),h=h.Next;if(a!==null)for(;a!==h;)for(this.FirstIsBottomPt(h,a)||(s=a),a=a.Next;n.IntPoint.op_Inequality(a.Pt,s.Pt);)a=a.Next;return s},n.Clipper.prototype.GetLowermostRec=function(s,a){s.BottomPt===null&&(s.BottomPt=this.GetBottomPt(s.Pts)),a.BottomPt===null&&(a.BottomPt=this.GetBottomPt(a.Pts));var h=s.BottomPt,d=a.BottomPt;return h.Pt.Y>d.Pt.Y?s:h.Pt.Y<d.Pt.Y?a:h.Pt.X<d.Pt.X?s:h.Pt.X>d.Pt.X||h.Next===h?a:d.Next===d||this.FirstIsBottomPt(h,d)?s:a},n.Clipper.prototype.OutRec1RightOfOutRec2=function(s,a){do if(s=s.FirstLeft,s===a)return!0;while(s!==null);return!1},n.Clipper.prototype.GetOutRec=function(s){for(var a=this.m_PolyOuts[s];a!==this.m_PolyOuts[a.Idx];)a=this.m_PolyOuts[a.Idx];return a},n.Clipper.prototype.AppendPolygon=function(s,a){var h=this.m_PolyOuts[s.OutIdx],d=this.m_PolyOuts[a.OutIdx],g;this.OutRec1RightOfOutRec2(h,d)?g=d:this.OutRec1RightOfOutRec2(d,h)?g=h:g=this.GetLowermostRec(h,d);var b=h.Pts,C=b.Prev,G=d.Pts,X=G.Prev;s.Side===n.EdgeSide.esLeft?a.Side===n.EdgeSide.esLeft?(this.ReversePolyPtLinks(G),G.Next=b,b.Prev=G,C.Next=X,X.Prev=C,h.Pts=X):(X.Next=b,b.Prev=X,G.Prev=C,C.Next=G,h.Pts=G):a.Side===n.EdgeSide.esRight?(this.ReversePolyPtLinks(G),C.Next=X,X.Prev=C,G.Next=b,b.Prev=G):(C.Next=G,G.Prev=C,b.Prev=X,X.Next=b),h.BottomPt=null,g===d&&(d.FirstLeft!==h&&(h.FirstLeft=d.FirstLeft),h.IsHole=d.IsHole),d.Pts=null,d.BottomPt=null,d.FirstLeft=h;var it=s.OutIdx,xt=a.OutIdx;s.OutIdx=-1,a.OutIdx=-1;for(var pt=this.m_ActiveEdges;pt!==null;){if(pt.OutIdx===xt){pt.OutIdx=it,pt.Side=s.Side;break}pt=pt.NextInAEL}d.Idx=h.Idx},n.Clipper.prototype.ReversePolyPtLinks=function(s){if(s!==null){var a,h;a=s;do h=a.Next,a.Next=a.Prev,a.Prev=h,a=h;while(a!==s)}},n.Clipper.SwapSides=function(s,a){var h=s.Side;s.Side=a.Side,a.Side=h},n.Clipper.SwapPolyIndexes=function(s,a){var h=s.OutIdx;s.OutIdx=a.OutIdx,a.OutIdx=h},n.Clipper.prototype.IntersectEdges=function(s,a,h){var d=s.OutIdx>=0,g=a.OutIdx>=0;if(n.use_xyz&&this.SetZ(h,s,a),n.use_lines&&(s.WindDelta===0||a.WindDelta===0)){if(s.WindDelta===0&&a.WindDelta===0)return;s.PolyTyp===a.PolyTyp&&s.WindDelta!==a.WindDelta&&this.m_ClipType===n.ClipType.ctUnion?s.WindDelta===0?g&&(this.AddOutPt(s,h),d&&(s.OutIdx=-1)):d&&(this.AddOutPt(a,h),g&&(a.OutIdx=-1)):s.PolyTyp!==a.PolyTyp&&(s.WindDelta===0&&Math.abs(a.WindCnt)===1&&(this.m_ClipType!==n.ClipType.ctUnion||a.WindCnt2===0)?(this.AddOutPt(s,h),d&&(s.OutIdx=-1)):a.WindDelta===0&&Math.abs(s.WindCnt)===1&&(this.m_ClipType!==n.ClipType.ctUnion||s.WindCnt2===0)&&(this.AddOutPt(a,h),g&&(a.OutIdx=-1)));return}if(s.PolyTyp===a.PolyTyp)if(this.IsEvenOddFillType(s)){var b=s.WindCnt;s.WindCnt=a.WindCnt,a.WindCnt=b}else s.WindCnt+a.WindDelta===0?s.WindCnt=-s.WindCnt:s.WindCnt+=a.WindDelta,a.WindCnt-s.WindDelta===0?a.WindCnt=-a.WindCnt:a.WindCnt-=s.WindDelta;else this.IsEvenOddFillType(a)?s.WindCnt2=s.WindCnt2===0?1:0:s.WindCnt2+=a.WindDelta,this.IsEvenOddFillType(s)?a.WindCnt2=a.WindCnt2===0?1:0:a.WindCnt2-=s.WindDelta;var C,G,X,it;s.PolyTyp===n.PolyType.ptSubject?(C=this.m_SubjFillType,X=this.m_ClipFillType):(C=this.m_ClipFillType,X=this.m_SubjFillType),a.PolyTyp===n.PolyType.ptSubject?(G=this.m_SubjFillType,it=this.m_ClipFillType):(G=this.m_ClipFillType,it=this.m_SubjFillType);var xt,pt;switch(C){case n.PolyFillType.pftPositive:xt=s.WindCnt;break;case n.PolyFillType.pftNegative:xt=-s.WindCnt;break;default:xt=Math.abs(s.WindCnt);break}switch(G){case n.PolyFillType.pftPositive:pt=a.WindCnt;break;case n.PolyFillType.pftNegative:pt=-a.WindCnt;break;default:pt=Math.abs(a.WindCnt);break}if(d&&g)xt!==0&&xt!==1||pt!==0&&pt!==1||s.PolyTyp!==a.PolyTyp&&this.m_ClipType!==n.ClipType.ctXor?this.AddLocalMaxPoly(s,a,h):(this.AddOutPt(s,h),this.AddOutPt(a,h),n.Clipper.SwapSides(s,a),n.Clipper.SwapPolyIndexes(s,a));else if(d)(pt===0||pt===1)&&(this.AddOutPt(s,h),n.Clipper.SwapSides(s,a),n.Clipper.SwapPolyIndexes(s,a));else if(g)(xt===0||xt===1)&&(this.AddOutPt(a,h),n.Clipper.SwapSides(s,a),n.Clipper.SwapPolyIndexes(s,a));else if((xt===0||xt===1)&&(pt===0||pt===1)){var Ot,Kt;switch(X){case n.PolyFillType.pftPositive:Ot=s.WindCnt2;break;case n.PolyFillType.pftNegative:Ot=-s.WindCnt2;break;default:Ot=Math.abs(s.WindCnt2);break}switch(it){case n.PolyFillType.pftPositive:Kt=a.WindCnt2;break;case n.PolyFillType.pftNegative:Kt=-a.WindCnt2;break;default:Kt=Math.abs(a.WindCnt2);break}if(s.PolyTyp!==a.PolyTyp)this.AddLocalMinPoly(s,a,h);else if(xt===1&&pt===1)switch(this.m_ClipType){case n.ClipType.ctIntersection:Ot>0&&Kt>0&&this.AddLocalMinPoly(s,a,h);break;case n.ClipType.ctUnion:Ot<=0&&Kt<=0&&this.AddLocalMinPoly(s,a,h);break;case n.ClipType.ctDifference:(s.PolyTyp===n.PolyType.ptClip&&Ot>0&&Kt>0||s.PolyTyp===n.PolyType.ptSubject&&Ot<=0&&Kt<=0)&&this.AddLocalMinPoly(s,a,h);break;case n.ClipType.ctXor:this.AddLocalMinPoly(s,a,h);break}else n.Clipper.SwapSides(s,a)}},n.Clipper.prototype.DeleteFromSEL=function(s){var a=s.PrevInSEL,h=s.NextInSEL;a===null&&h===null&&s!==this.m_SortedEdges||(a!==null?a.NextInSEL=h:this.m_SortedEdges=h,h!==null&&(h.PrevInSEL=a),s.NextInSEL=null,s.PrevInSEL=null)},n.Clipper.prototype.ProcessHorizontals=function(){for(var s={};this.PopEdgeFromSEL(s);)this.ProcessHorizontal(s.v)},n.Clipper.prototype.GetHorzDirection=function(s,a){s.Bot.X<s.Top.X?(a.Left=s.Bot.X,a.Right=s.Top.X,a.Dir=n.Direction.dLeftToRight):(a.Left=s.Top.X,a.Right=s.Bot.X,a.Dir=n.Direction.dRightToLeft)},n.Clipper.prototype.ProcessHorizontal=function(s){var a={Dir:null,Left:null,Right:null};this.GetHorzDirection(s,a);for(var h=a.Dir,d=a.Left,g=a.Right,b=s.WindDelta===0,C=s,G=null;C.NextInLML!==null&&n.ClipperBase.IsHorizontal(C.NextInLML);)C=C.NextInLML;C.NextInLML===null&&(G=this.GetMaximaPair(C));var X=this.m_Maxima;if(X!==null)if(h===n.Direction.dLeftToRight){for(;X!==null&&X.X<=s.Bot.X;)X=X.Next;X!==null&&X.X>=C.Top.X&&(X=null)}else{for(;X.Next!==null&&X.Next.X<s.Bot.X;)X=X.Next;X.X<=C.Top.X&&(X=null)}for(var it=null;;){for(var xt=s===C,pt=this.GetNextInAEL(s,h);pt!==null;){if(X!==null)if(h===n.Direction.dLeftToRight)for(;X!==null&&X.X<pt.Curr.X;)s.OutIdx>=0&&!b&&this.AddOutPt(s,new n.IntPoint2(X.X,s.Bot.Y)),X=X.Next;else for(;X!==null&&X.X>pt.Curr.X;)s.OutIdx>=0&&!b&&this.AddOutPt(s,new n.IntPoint2(X.X,s.Bot.Y)),X=X.Prev;if(h===n.Direction.dLeftToRight&&pt.Curr.X>g||h===n.Direction.dRightToLeft&&pt.Curr.X<d||pt.Curr.X===s.Top.X&&s.NextInLML!==null&&pt.Dx<s.NextInLML.Dx)break;if(s.OutIdx>=0&&!b){n.use_xyz&&(h===n.Direction.dLeftToRight?this.SetZ(pt.Curr,s,pt):this.SetZ(pt.Curr,pt,s)),it=this.AddOutPt(s,pt.Curr);for(var Ot=this.m_SortedEdges;Ot!==null;){if(Ot.OutIdx>=0&&this.HorzSegmentsOverlap(s.Bot.X,s.Top.X,Ot.Bot.X,Ot.Top.X)){var Kt=this.GetLastOutPt(Ot);this.AddJoin(Kt,it,Ot.Top)}Ot=Ot.NextInSEL}this.AddGhostJoin(it,s.Bot)}if(pt===G&&xt){s.OutIdx>=0&&this.AddLocalMaxPoly(s,G,s.Top),this.DeleteFromAEL(s),this.DeleteFromAEL(G);return}if(h===n.Direction.dLeftToRight){var le=new n.IntPoint2(pt.Curr.X,s.Curr.Y);this.IntersectEdges(s,pt,le)}else{var le=new n.IntPoint2(pt.Curr.X,s.Curr.Y);this.IntersectEdges(pt,s,le)}var he=this.GetNextInAEL(pt,h);this.SwapPositionsInAEL(s,pt),pt=he}if(s.NextInLML===null||!n.ClipperBase.IsHorizontal(s.NextInLML))break;s=this.UpdateEdgeIntoAEL(s),s.OutIdx>=0&&this.AddOutPt(s,s.Bot),a={Dir:h,Left:d,Right:g},this.GetHorzDirection(s,a),h=a.Dir,d=a.Left,g=a.Right}if(s.OutIdx>=0&&it===null){it=this.GetLastOutPt(s);for(var Ot=this.m_SortedEdges;Ot!==null;){if(Ot.OutIdx>=0&&this.HorzSegmentsOverlap(s.Bot.X,s.Top.X,Ot.Bot.X,Ot.Top.X)){var Kt=this.GetLastOutPt(Ot);this.AddJoin(Kt,it,Ot.Top)}Ot=Ot.NextInSEL}this.AddGhostJoin(it,s.Top)}if(s.NextInLML!==null)if(s.OutIdx>=0){if(it=this.AddOutPt(s,s.Top),s=this.UpdateEdgeIntoAEL(s),s.WindDelta===0)return;var _e=s.PrevInAEL,he=s.NextInAEL;if(_e!==null&&_e.Curr.X===s.Bot.X&&_e.Curr.Y===s.Bot.Y&&_e.WindDelta===0&&_e.OutIdx>=0&&_e.Curr.Y>_e.Top.Y&&n.ClipperBase.SlopesEqual3(s,_e,this.m_UseFullRange)){var Kt=this.AddOutPt(_e,s.Bot);this.AddJoin(it,Kt,s.Top)}else if(he!==null&&he.Curr.X===s.Bot.X&&he.Curr.Y===s.Bot.Y&&he.WindDelta!==0&&he.OutIdx>=0&&he.Curr.Y>he.Top.Y&&n.ClipperBase.SlopesEqual3(s,he,this.m_UseFullRange)){var Kt=this.AddOutPt(he,s.Bot);this.AddJoin(it,Kt,s.Top)}}else s=this.UpdateEdgeIntoAEL(s);else s.OutIdx>=0&&this.AddOutPt(s,s.Top),this.DeleteFromAEL(s)},n.Clipper.prototype.GetNextInAEL=function(s,a){return a===n.Direction.dLeftToRight?s.NextInAEL:s.PrevInAEL},n.Clipper.prototype.IsMinima=function(s){return s!==null&&s.Prev.NextInLML!==s&&s.Next.NextInLML!==s},n.Clipper.prototype.IsMaxima=function(s,a){return s!==null&&s.Top.Y===a&&s.NextInLML===null},n.Clipper.prototype.IsIntermediate=function(s,a){return s.Top.Y===a&&s.NextInLML!==null},n.Clipper.prototype.GetMaximaPair=function(s){return n.IntPoint.op_Equality(s.Next.Top,s.Top)&&s.Next.NextInLML===null?s.Next:n.IntPoint.op_Equality(s.Prev.Top,s.Top)&&s.Prev.NextInLML===null?s.Prev:null},n.Clipper.prototype.GetMaximaPairEx=function(s){var a=this.GetMaximaPair(s);return a===null||a.OutIdx===n.ClipperBase.Skip||a.NextInAEL===a.PrevInAEL&&!n.ClipperBase.IsHorizontal(a)?null:a},n.Clipper.prototype.ProcessIntersections=function(s){if(this.m_ActiveEdges===null)return!0;try{if(this.BuildIntersectList(s),this.m_IntersectList.length===0)return!0;if(this.m_IntersectList.length===1||this.FixupIntersectionOrder())this.ProcessIntersectList();else return!1}catch{this.m_SortedEdges=null,this.m_IntersectList.length=0,n.Error("ProcessIntersections error")}return this.m_SortedEdges=null,!0},n.Clipper.prototype.BuildIntersectList=function(s){if(this.m_ActiveEdges!==null){var a=this.m_ActiveEdges;for(this.m_SortedEdges=a;a!==null;)a.PrevInSEL=a.PrevInAEL,a.NextInSEL=a.NextInAEL,a.Curr.X=n.Clipper.TopX(a,s),a=a.NextInAEL;for(var h=!0;h&&this.m_SortedEdges!==null;){for(h=!1,a=this.m_SortedEdges;a.NextInSEL!==null;){var d=a.NextInSEL,g=new n.IntPoint0;if(a.Curr.X>d.Curr.X){this.IntersectPoint(a,d,g),g.Y<s&&(g=new n.IntPoint2(n.Clipper.TopX(a,s),s));var b=new n.IntersectNode;b.Edge1=a,b.Edge2=d,b.Pt.X=g.X,b.Pt.Y=g.Y,n.use_xyz&&(b.Pt.Z=g.Z),this.m_IntersectList.push(b),this.SwapPositionsInSEL(a,d),h=!0}else a=d}if(a.PrevInSEL!==null)a.PrevInSEL.NextInSEL=null;else break}this.m_SortedEdges=null}},n.Clipper.prototype.EdgesAdjacent=function(s){return s.Edge1.NextInSEL===s.Edge2||s.Edge1.PrevInSEL===s.Edge2},n.Clipper.IntersectNodeSort=function(s,a){return a.Pt.Y-s.Pt.Y},n.Clipper.prototype.FixupIntersectionOrder=function(){this.m_IntersectList.sort(this.m_IntersectNodeComparer),this.CopyAELToSEL();for(var s=this.m_IntersectList.length,a=0;a<s;a++){if(!this.EdgesAdjacent(this.m_IntersectList[a])){for(var h=a+1;h<s&&!this.EdgesAdjacent(this.m_IntersectList[h]);)h++;if(h===s)return!1;var d=this.m_IntersectList[a];this.m_IntersectList[a]=this.m_IntersectList[h],this.m_IntersectList[h]=d}this.SwapPositionsInSEL(this.m_IntersectList[a].Edge1,this.m_IntersectList[a].Edge2)}return!0},n.Clipper.prototype.ProcessIntersectList=function(){for(var s=0,a=this.m_IntersectList.length;s<a;s++){var h=this.m_IntersectList[s];this.IntersectEdges(h.Edge1,h.Edge2,h.Pt),this.SwapPositionsInAEL(h.Edge1,h.Edge2)}this.m_IntersectList.length=0};var Fe=function(s){return s<0?Math.ceil(s-.5):Math.round(s)},Ln=function(s){return s<0?Math.ceil(s-.5):Math.floor(s+.5)},Ts=function(s){return s<0?-Math.round(Math.abs(s)):Math.round(s)},Qe=function(s){return s<0?(s-=.5,s<-2147483648?Math.ceil(s):s|0):(s+=.5,s>2147483647?Math.floor(s):s|0)};r.msie?n.Clipper.Round=Fe:r.chromium?n.Clipper.Round=Ts:r.safari?n.Clipper.Round=Qe:n.Clipper.Round=Ln,n.Clipper.TopX=function(s,a){return a===s.Top.Y?s.Top.X:s.Bot.X+n.Clipper.Round(s.Dx*(a-s.Bot.Y))},n.Clipper.prototype.IntersectPoint=function(s,a,h){h.X=0,h.Y=0;var d,g;if(s.Dx===a.Dx){h.Y=s.Curr.Y,h.X=n.Clipper.TopX(s,h.Y);return}if(s.Delta.X===0)h.X=s.Bot.X,n.ClipperBase.IsHorizontal(a)?h.Y=a.Bot.Y:(g=a.Bot.Y-a.Bot.X/a.Dx,h.Y=n.Clipper.Round(h.X/a.Dx+g));else if(a.Delta.X===0)h.X=a.Bot.X,n.ClipperBase.IsHorizontal(s)?h.Y=s.Bot.Y:(d=s.Bot.Y-s.Bot.X/s.Dx,h.Y=n.Clipper.Round(h.X/s.Dx+d));else{d=s.Bot.X-s.Bot.Y*s.Dx,g=a.Bot.X-a.Bot.Y*a.Dx;var b=(g-d)/(s.Dx-a.Dx);h.Y=n.Clipper.Round(b),Math.abs(s.Dx)<Math.abs(a.Dx)?h.X=n.Clipper.Round(s.Dx*b+d):h.X=n.Clipper.Round(a.Dx*b+g)}if(h.Y<s.Top.Y||h.Y<a.Top.Y){if(s.Top.Y>a.Top.Y)return h.Y=s.Top.Y,h.X=n.Clipper.TopX(a,s.Top.Y),h.X<s.Top.X;h.Y=a.Top.Y,Math.abs(s.Dx)<Math.abs(a.Dx)?h.X=n.Clipper.TopX(s,h.Y):h.X=n.Clipper.TopX(a,h.Y)}h.Y>s.Curr.Y&&(h.Y=s.Curr.Y,Math.abs(s.Dx)>Math.abs(a.Dx)?h.X=n.Clipper.TopX(a,h.Y):h.X=n.Clipper.TopX(s,h.Y))},n.Clipper.prototype.ProcessEdgesAtTopOfScanbeam=function(s){for(var a=this.m_ActiveEdges;a!==null;){var h=this.IsMaxima(a,s);if(h){var d=this.GetMaximaPairEx(a);h=d===null||!n.ClipperBase.IsHorizontal(d)}if(h){this.StrictlySimple&&this.InsertMaxima(a.Top.X);var g=a.PrevInAEL;this.DoMaxima(a),g===null?a=this.m_ActiveEdges:a=g.NextInAEL}else{if(this.IsIntermediate(a,s)&&n.ClipperBase.IsHorizontal(a.NextInLML)?(a=this.UpdateEdgeIntoAEL(a),a.OutIdx>=0&&this.AddOutPt(a,a.Bot),this.AddEdgeToSEL(a)):(a.Curr.X=n.Clipper.TopX(a,s),a.Curr.Y=s),n.use_xyz&&(a.Top.Y===s?a.Curr.Z=a.Top.Z:a.Bot.Y===s?a.Curr.Z=a.Bot.Z:a.Curr.Z=0),this.StrictlySimple){var g=a.PrevInAEL;if(a.OutIdx>=0&&a.WindDelta!==0&&g!==null&&g.OutIdx>=0&&g.Curr.X===a.Curr.X&&g.WindDelta!==0){var b=new n.IntPoint1(a.Curr);n.use_xyz&&this.SetZ(b,g,a);var C=this.AddOutPt(g,b),G=this.AddOutPt(a,b);this.AddJoin(C,G,b)}}a=a.NextInAEL}}for(this.ProcessHorizontals(),this.m_Maxima=null,a=this.m_ActiveEdges;a!==null;){if(this.IsIntermediate(a,s)){var C=null;a.OutIdx>=0&&(C=this.AddOutPt(a,a.Top)),a=this.UpdateEdgeIntoAEL(a);var g=a.PrevInAEL,X=a.NextInAEL;if(g!==null&&g.Curr.X===a.Bot.X&&g.Curr.Y===a.Bot.Y&&C!==null&&g.OutIdx>=0&&g.Curr.Y===g.Top.Y&&n.ClipperBase.SlopesEqual5(a.Curr,a.Top,g.Curr,g.Top,this.m_UseFullRange)&&a.WindDelta!==0&&g.WindDelta!==0){var G=this.AddOutPt(ePrev2,a.Bot);this.AddJoin(C,G,a.Top)}else if(X!==null&&X.Curr.X===a.Bot.X&&X.Curr.Y===a.Bot.Y&&C!==null&&X.OutIdx>=0&&X.Curr.Y===X.Top.Y&&n.ClipperBase.SlopesEqual5(a.Curr,a.Top,X.Curr,X.Top,this.m_UseFullRange)&&a.WindDelta!==0&&X.WindDelta!==0){var G=this.AddOutPt(X,a.Bot);this.AddJoin(C,G,a.Top)}}a=a.NextInAEL}},n.Clipper.prototype.DoMaxima=function(s){var a=this.GetMaximaPairEx(s);if(a===null){s.OutIdx>=0&&this.AddOutPt(s,s.Top),this.DeleteFromAEL(s);return}for(var h=s.NextInAEL;h!==null&&h!==a;)this.IntersectEdges(s,h,s.Top),this.SwapPositionsInAEL(s,h),h=s.NextInAEL;s.OutIdx===-1&&a.OutIdx===-1?(this.DeleteFromAEL(s),this.DeleteFromAEL(a)):s.OutIdx>=0&&a.OutIdx>=0?(s.OutIdx>=0&&this.AddLocalMaxPoly(s,a,s.Top),this.DeleteFromAEL(s),this.DeleteFromAEL(a)):n.use_lines&&s.WindDelta===0?(s.OutIdx>=0&&(this.AddOutPt(s,s.Top),s.OutIdx=n.ClipperBase.Unassigned),this.DeleteFromAEL(s),a.OutIdx>=0&&(this.AddOutPt(a,s.Top),a.OutIdx=n.ClipperBase.Unassigned),this.DeleteFromAEL(a)):n.Error("DoMaxima error")},n.Clipper.ReversePaths=function(s){for(var a=0,h=s.length;a<h;a++)s[a].reverse()},n.Clipper.Orientation=function(s){return n.Clipper.Area(s)>=0},n.Clipper.prototype.PointCount=function(s){if(s===null)return 0;var a=0,h=s;do a++,h=h.Next;while(h!==s);return a},n.Clipper.prototype.BuildResult=function(s){n.Clear(s);for(var a=0,h=this.m_PolyOuts.length;a<h;a++){var d=this.m_PolyOuts[a];if(d.Pts!==null){var g=d.Pts.Prev,b=this.PointCount(g);if(!(b<2)){for(var C=new Array(b),G=0;G<b;G++)C[G]=g.Pt,g=g.Prev;s.push(C)}}}},n.Clipper.prototype.BuildResult2=function(s){s.Clear();for(var a=0,h=this.m_PolyOuts.length;a<h;a++){var d=this.m_PolyOuts[a],g=this.PointCount(d.Pts);if(!(d.IsOpen&&g<2||!d.IsOpen&&g<3)){this.FixHoleLinkage(d);var b=new n.PolyNode;s.m_AllPolys.push(b),d.PolyNode=b,b.m_polygon.length=g;for(var C=d.Pts.Prev,G=0;G<g;G++)b.m_polygon[G]=C.Pt,C=C.Prev}}for(var a=0,h=this.m_PolyOuts.length;a<h;a++){var d=this.m_PolyOuts[a];d.PolyNode!==null&&(d.IsOpen?(d.PolyNode.IsOpen=!0,s.AddChild(d.PolyNode)):d.FirstLeft!==null&&d.FirstLeft.PolyNode!==null?d.FirstLeft.PolyNode.AddChild(d.PolyNode):s.AddChild(d.PolyNode))}},n.Clipper.prototype.FixupOutPolyline=function(s){for(var a=s.Pts,h=a.Prev;a!==h;)if(a=a.Next,n.IntPoint.op_Equality(a.Pt,a.Prev.Pt)){a===h&&(h=a.Prev);var d=a.Prev;d.Next=a.Next,a.Next.Prev=d,a=d}a===a.Prev&&(s.Pts=null)},n.Clipper.prototype.FixupOutPolygon=function(s){var a=null;s.BottomPt=null;for(var h=s.Pts,d=this.PreserveCollinear||this.StrictlySimple;;){if(h.Prev===h||h.Prev===h.Next){s.Pts=null;return}if(n.IntPoint.op_Equality(h.Pt,h.Next.Pt)||n.IntPoint.op_Equality(h.Pt,h.Prev.Pt)||n.ClipperBase.SlopesEqual4(h.Prev.Pt,h.Pt,h.Next.Pt,this.m_UseFullRange)&&(!d||!this.Pt2IsBetweenPt1AndPt3(h.Prev.Pt,h.Pt,h.Next.Pt)))a=null,h.Prev.Next=h.Next,h.Next.Prev=h.Prev,h=h.Prev;else{if(h===a)break;a===null&&(a=h),h=h.Next}}s.Pts=h},n.Clipper.prototype.DupOutPt=function(s,a){var h=new n.OutPt;return h.Pt.X=s.Pt.X,h.Pt.Y=s.Pt.Y,n.use_xyz&&(h.Pt.Z=s.Pt.Z),h.Idx=s.Idx,a?(h.Next=s.Next,h.Prev=s,s.Next.Prev=h,s.Next=h):(h.Prev=s.Prev,h.Next=s,s.Prev.Next=h,s.Prev=h),h},n.Clipper.prototype.GetOverlap=function(s,a,h,d,g){return s<a?h<d?(g.Left=Math.max(s,h),g.Right=Math.min(a,d)):(g.Left=Math.max(s,d),g.Right=Math.min(a,h)):h<d?(g.Left=Math.max(a,h),g.Right=Math.min(s,d)):(g.Left=Math.max(a,d),g.Right=Math.min(s,h)),g.Left<g.Right},n.Clipper.prototype.JoinHorz=function(s,a,h,d,g,b){var C=s.Pt.X>a.Pt.X?n.Direction.dRightToLeft:n.Direction.dLeftToRight,G=h.Pt.X>d.Pt.X?n.Direction.dRightToLeft:n.Direction.dLeftToRight;if(C===G)return!1;if(C===n.Direction.dLeftToRight){for(;s.Next.Pt.X<=g.X&&s.Next.Pt.X>=s.Pt.X&&s.Next.Pt.Y===g.Y;)s=s.Next;b&&s.Pt.X!==g.X&&(s=s.Next),a=this.DupOutPt(s,!b),n.IntPoint.op_Inequality(a.Pt,g)&&(s=a,s.Pt.X=g.X,s.Pt.Y=g.Y,n.use_xyz&&(s.Pt.Z=g.Z),a=this.DupOutPt(s,!b))}else{for(;s.Next.Pt.X>=g.X&&s.Next.Pt.X<=s.Pt.X&&s.Next.Pt.Y===g.Y;)s=s.Next;!b&&s.Pt.X!==g.X&&(s=s.Next),a=this.DupOutPt(s,b),n.IntPoint.op_Inequality(a.Pt,g)&&(s=a,s.Pt.X=g.X,s.Pt.Y=g.Y,n.use_xyz&&(s.Pt.Z=g.Z),a=this.DupOutPt(s,b))}if(G===n.Direction.dLeftToRight){for(;h.Next.Pt.X<=g.X&&h.Next.Pt.X>=h.Pt.X&&h.Next.Pt.Y===g.Y;)h=h.Next;b&&h.Pt.X!==g.X&&(h=h.Next),d=this.DupOutPt(h,!b),n.IntPoint.op_Inequality(d.Pt,g)&&(h=d,h.Pt.X=g.X,h.Pt.Y=g.Y,n.use_xyz&&(h.Pt.Z=g.Z),d=this.DupOutPt(h,!b))}else{for(;h.Next.Pt.X>=g.X&&h.Next.Pt.X<=h.Pt.X&&h.Next.Pt.Y===g.Y;)h=h.Next;!b&&h.Pt.X!==g.X&&(h=h.Next),d=this.DupOutPt(h,b),n.IntPoint.op_Inequality(d.Pt,g)&&(h=d,h.Pt.X=g.X,h.Pt.Y=g.Y,n.use_xyz&&(h.Pt.Z=g.Z),d=this.DupOutPt(h,b))}return C===n.Direction.dLeftToRight===b?(s.Prev=h,h.Next=s,a.Next=d,d.Prev=a):(s.Next=h,h.Prev=s,a.Prev=d,d.Next=a),!0},n.Clipper.prototype.JoinPoints=function(s,a,h){var d=s.OutPt1,g=new n.OutPt,b=s.OutPt2,C=new n.OutPt,G=s.OutPt1.Pt.Y===s.OffPt.Y;if(G&&n.IntPoint.op_Equality(s.OffPt,s.OutPt1.Pt)&&n.IntPoint.op_Equality(s.OffPt,s.OutPt2.Pt)){if(a!==h)return!1;for(g=s.OutPt1.Next;g!==d&&n.IntPoint.op_Equality(g.Pt,s.OffPt);)g=g.Next;var X=g.Pt.Y>s.OffPt.Y;for(C=s.OutPt2.Next;C!==b&&n.IntPoint.op_Equality(C.Pt,s.OffPt);)C=C.Next;var it=C.Pt.Y>s.OffPt.Y;return X===it?!1:X?(g=this.DupOutPt(d,!1),C=this.DupOutPt(b,!0),d.Prev=b,b.Next=d,g.Next=C,C.Prev=g,s.OutPt1=d,s.OutPt2=g,!0):(g=this.DupOutPt(d,!0),C=this.DupOutPt(b,!1),d.Next=b,b.Prev=d,g.Prev=C,C.Next=g,s.OutPt1=d,s.OutPt2=g,!0)}else if(G){for(g=d;d.Prev.Pt.Y===d.Pt.Y&&d.Prev!==g&&d.Prev!==b;)d=d.Prev;for(;g.Next.Pt.Y===g.Pt.Y&&g.Next!==d&&g.Next!==b;)g=g.Next;if(g.Next===d||g.Next===b)return!1;for(C=b;b.Prev.Pt.Y===b.Pt.Y&&b.Prev!==C&&b.Prev!==g;)b=b.Prev;for(;C.Next.Pt.Y===C.Pt.Y&&C.Next!==b&&C.Next!==d;)C=C.Next;if(C.Next===b||C.Next===d)return!1;var xt={Left:null,Right:null};if(!this.GetOverlap(d.Pt.X,g.Pt.X,b.Pt.X,C.Pt.X,xt))return!1;var pt=xt.Left,Ot=xt.Right,Kt=new n.IntPoint0,le;return d.Pt.X>=pt&&d.Pt.X<=Ot?(Kt.X=d.Pt.X,Kt.Y=d.Pt.Y,n.use_xyz&&(Kt.Z=d.Pt.Z),le=d.Pt.X>g.Pt.X):b.Pt.X>=pt&&b.Pt.X<=Ot?(Kt.X=b.Pt.X,Kt.Y=b.Pt.Y,n.use_xyz&&(Kt.Z=b.Pt.Z),le=b.Pt.X>C.Pt.X):g.Pt.X>=pt&&g.Pt.X<=Ot?(Kt.X=g.Pt.X,Kt.Y=g.Pt.Y,n.use_xyz&&(Kt.Z=g.Pt.Z),le=g.Pt.X>d.Pt.X):(Kt.X=C.Pt.X,Kt.Y=C.Pt.Y,n.use_xyz&&(Kt.Z=C.Pt.Z),le=C.Pt.X>b.Pt.X),s.OutPt1=d,s.OutPt2=b,this.JoinHorz(d,g,b,C,Kt,le)}else{for(g=d.Next;n.IntPoint.op_Equality(g.Pt,d.Pt)&&g!==d;)g=g.Next;var he=g.Pt.Y>d.Pt.Y||!n.ClipperBase.SlopesEqual4(d.Pt,g.Pt,s.OffPt,this.m_UseFullRange);if(he){for(g=d.Prev;n.IntPoint.op_Equality(g.Pt,d.Pt)&&g!==d;)g=g.Prev;if(g.Pt.Y>d.Pt.Y||!n.ClipperBase.SlopesEqual4(d.Pt,g.Pt,s.OffPt,this.m_UseFullRange))return!1}for(C=b.Next;n.IntPoint.op_Equality(C.Pt,b.Pt)&&C!==b;)C=C.Next;var _e=C.Pt.Y>b.Pt.Y||!n.ClipperBase.SlopesEqual4(b.Pt,C.Pt,s.OffPt,this.m_UseFullRange);if(_e){for(C=b.Prev;n.IntPoint.op_Equality(C.Pt,b.Pt)&&C!==b;)C=C.Prev;if(C.Pt.Y>b.Pt.Y||!n.ClipperBase.SlopesEqual4(b.Pt,C.Pt,s.OffPt,this.m_UseFullRange))return!1}return g===d||C===b||g===C||a===h&&he===_e?!1:he?(g=this.DupOutPt(d,!1),C=this.DupOutPt(b,!0),d.Prev=b,b.Next=d,g.Next=C,C.Prev=g,s.OutPt1=d,s.OutPt2=g,!0):(g=this.DupOutPt(d,!0),C=this.DupOutPt(b,!1),d.Next=b,b.Prev=d,g.Prev=C,C.Next=g,s.OutPt1=d,s.OutPt2=g,!0)}},n.Clipper.GetBounds=function(s){for(var a=0,h=s.length;a<h&&s[a].length===0;)a++;if(a===h)return new n.IntRect(0,0,0,0);var d=new n.IntRect;for(d.left=s[a][0].X,d.right=d.left,d.top=s[a][0].Y,d.bottom=d.top;a<h;a++)for(var g=0,b=s[a].length;g<b;g++)s[a][g].X<d.left?d.left=s[a][g].X:s[a][g].X>d.right&&(d.right=s[a][g].X),s[a][g].Y<d.top?d.top=s[a][g].Y:s[a][g].Y>d.bottom&&(d.bottom=s[a][g].Y);return d},n.Clipper.prototype.GetBounds2=function(s){var a=s,h=new n.IntRect;for(h.left=s.Pt.X,h.right=s.Pt.X,h.top=s.Pt.Y,h.bottom=s.Pt.Y,s=s.Next;s!==a;)s.Pt.X<h.left&&(h.left=s.Pt.X),s.Pt.X>h.right&&(h.right=s.Pt.X),s.Pt.Y<h.top&&(h.top=s.Pt.Y),s.Pt.Y>h.bottom&&(h.bottom=s.Pt.Y),s=s.Next;return h},n.Clipper.PointInPolygon=function(s,a){var h=0,d=a.length;if(d<3)return 0;for(var g=a[0],b=1;b<=d;++b){var C=b===d?a[0]:a[b];if(C.Y===s.Y&&(C.X===s.X||g.Y===s.Y&&C.X>s.X==g.X<s.X))return-1;if(g.Y<s.Y!=C.Y<s.Y){if(g.X>=s.X)if(C.X>s.X)h=1-h;else{var G=(g.X-s.X)*(C.Y-s.Y)-(C.X-s.X)*(g.Y-s.Y);if(G===0)return-1;G>0==C.Y>g.Y&&(h=1-h)}else if(C.X>s.X){var G=(g.X-s.X)*(C.Y-s.Y)-(C.X-s.X)*(g.Y-s.Y);if(G===0)return-1;G>0==C.Y>g.Y&&(h=1-h)}}g=C}return h},n.Clipper.prototype.PointInPolygon=function(s,a){var h=0,d=a,g=s.X,b=s.Y,C=a.Pt.X,G=a.Pt.Y;do{a=a.Next;var X=a.Pt.X,it=a.Pt.Y;if(it===b&&(X===g||G===b&&X>g==C<g))return-1;if(G<b!=it<b){if(C>=g)if(X>g)h=1-h;else{var xt=(C-g)*(it-b)-(X-g)*(G-b);if(xt===0)return-1;xt>0==it>G&&(h=1-h)}else if(X>g){var xt=(C-g)*(it-b)-(X-g)*(G-b);if(xt===0)return-1;xt>0==it>G&&(h=1-h)}}C=X,G=it}while(d!==a);return h},n.Clipper.prototype.Poly2ContainsPoly1=function(s,a){var h=s;do{var d=this.PointInPolygon(h.Pt,a);if(d>=0)return d>0;h=h.Next}while(h!==s);return!0},n.Clipper.prototype.FixupFirstLefts1=function(s,a){for(var h,d,g=0,b=this.m_PolyOuts.length;g<b;g++)h=this.m_PolyOuts[g],d=n.Clipper.ParseFirstLeft(h.FirstLeft),h.Pts!==null&&d===s&&this.Poly2ContainsPoly1(h.Pts,a.Pts)&&(h.FirstLeft=a)},n.Clipper.prototype.FixupFirstLefts2=function(s,a){for(var h=a.FirstLeft,d,g,b=0,C=this.m_PolyOuts.length;b<C;b++)d=this.m_PolyOuts[b],!(d.Pts===null||d===a||d===s)&&(g=n.Clipper.ParseFirstLeft(d.FirstLeft),!(g!==h&&g!==s&&g!==a)&&(this.Poly2ContainsPoly1(d.Pts,s.Pts)?d.FirstLeft=s:this.Poly2ContainsPoly1(d.Pts,a.Pts)?d.FirstLeft=a:(d.FirstLeft===s||d.FirstLeft===a)&&(d.FirstLeft=h)))},n.Clipper.prototype.FixupFirstLefts3=function(s,a){for(var h,d,g=0,b=this.m_PolyOuts.length;g<b;g++)h=this.m_PolyOuts[g],d=n.Clipper.ParseFirstLeft(h.FirstLeft),h.Pts!==null&&d===s&&(h.FirstLeft=a)},n.Clipper.ParseFirstLeft=function(s){for(;s!==null&&s.Pts===null;)s=s.FirstLeft;return s},n.Clipper.prototype.JoinCommonEdges=function(){for(var s=0,a=this.m_Joins.length;s<a;s++){var h=this.m_Joins[s],d=this.GetOutRec(h.OutPt1.Idx),g=this.GetOutRec(h.OutPt2.Idx);if(!(d.Pts===null||g.Pts===null)&&!(d.IsOpen||g.IsOpen)){var b;d===g?b=d:this.OutRec1RightOfOutRec2(d,g)?b=g:this.OutRec1RightOfOutRec2(g,d)?b=d:b=this.GetLowermostRec(d,g),this.JoinPoints(h,d,g)&&(d===g?(d.Pts=h.OutPt1,d.BottomPt=null,g=this.CreateOutRec(),g.Pts=h.OutPt2,this.UpdateOutPtIdxs(g),this.Poly2ContainsPoly1(g.Pts,d.Pts)?(g.IsHole=!d.IsHole,g.FirstLeft=d,this.m_UsingPolyTree&&this.FixupFirstLefts2(g,d),(g.IsHole^this.ReverseSolution)==this.Area$1(g)>0&&this.ReversePolyPtLinks(g.Pts)):this.Poly2ContainsPoly1(d.Pts,g.Pts)?(g.IsHole=d.IsHole,d.IsHole=!g.IsHole,g.FirstLeft=d.FirstLeft,d.FirstLeft=g,this.m_UsingPolyTree&&this.FixupFirstLefts2(d,g),(d.IsHole^this.ReverseSolution)==this.Area$1(d)>0&&this.ReversePolyPtLinks(d.Pts)):(g.IsHole=d.IsHole,g.FirstLeft=d.FirstLeft,this.m_UsingPolyTree&&this.FixupFirstLefts1(d,g))):(g.Pts=null,g.BottomPt=null,g.Idx=d.Idx,d.IsHole=b.IsHole,b===g&&(d.FirstLeft=g.FirstLeft),g.FirstLeft=d,this.m_UsingPolyTree&&this.FixupFirstLefts3(g,d)))}}},n.Clipper.prototype.UpdateOutPtIdxs=function(s){var a=s.Pts;do a.Idx=s.Idx,a=a.Prev;while(a!==s.Pts)},n.Clipper.prototype.DoSimplePolygons=function(){for(var s=0;s<this.m_PolyOuts.length;){var a=this.m_PolyOuts[s++],h=a.Pts;if(!(h===null||a.IsOpen))do{for(var d=h.Next;d!==a.Pts;){if(n.IntPoint.op_Equality(h.Pt,d.Pt)&&d.Next!==h&&d.Prev!==h){var g=h.Prev,b=d.Prev;h.Prev=b,b.Next=h,d.Prev=g,g.Next=d,a.Pts=h;var C=this.CreateOutRec();C.Pts=d,this.UpdateOutPtIdxs(C),this.Poly2ContainsPoly1(C.Pts,a.Pts)?(C.IsHole=!a.IsHole,C.FirstLeft=a,this.m_UsingPolyTree&&this.FixupFirstLefts2(C,a)):this.Poly2ContainsPoly1(a.Pts,C.Pts)?(C.IsHole=a.IsHole,a.IsHole=!C.IsHole,C.FirstLeft=a.FirstLeft,a.FirstLeft=C,this.m_UsingPolyTree&&this.FixupFirstLefts2(a,C)):(C.IsHole=a.IsHole,C.FirstLeft=a.FirstLeft,this.m_UsingPolyTree&&this.FixupFirstLefts1(a,C)),d=h}d=d.Next}h=h.Next}while(h!==a.Pts)}},n.Clipper.Area=function(s){if(!Array.isArray(s))return 0;var a=s.length;if(a<3)return 0;for(var h=0,d=0,g=a-1;d<a;++d)h+=(s[g].X+s[d].X)*(s[g].Y-s[d].Y),g=d;return-h*.5},n.Clipper.prototype.Area=function(s){var a=s;if(s===null)return 0;var h=0;do h=h+(s.Prev.Pt.X+s.Pt.X)*(s.Prev.Pt.Y-s.Pt.Y),s=s.Next;while(s!==a);return h*.5},n.Clipper.prototype.Area$1=function(s){return this.Area(s.Pts)},n.Clipper.SimplifyPolygon=function(s,a){var h=new Array,d=new n.Clipper(0);return d.StrictlySimple=!0,d.AddPath(s,n.PolyType.ptSubject,!0),d.Execute(n.ClipType.ctUnion,h,a,a),h},n.Clipper.SimplifyPolygons=function(s,a){typeof a>"u"&&(a=n.PolyFillType.pftEvenOdd);var h=new Array,d=new n.Clipper(0);return d.StrictlySimple=!0,d.AddPaths(s,n.PolyType.ptSubject,!0),d.Execute(n.ClipType.ctUnion,h,a,a),h},n.Clipper.DistanceSqrd=function(s,a){var h=s.X-a.X,d=s.Y-a.Y;return h*h+d*d},n.Clipper.DistanceFromLineSqrd=function(s,a,h){var d=a.Y-h.Y,g=h.X-a.X,b=d*a.X+g*a.Y;return b=d*s.X+g*s.Y-b,b*b/(d*d+g*g)},n.Clipper.SlopesNearCollinear=function(s,a,h,d){return Math.abs(s.X-a.X)>Math.abs(s.Y-a.Y)?s.X>a.X==s.X<h.X?n.Clipper.DistanceFromLineSqrd(s,a,h)<d:a.X>s.X==a.X<h.X?n.Clipper.DistanceFromLineSqrd(a,s,h)<d:n.Clipper.DistanceFromLineSqrd(h,s,a)<d:s.Y>a.Y==s.Y<h.Y?n.Clipper.DistanceFromLineSqrd(s,a,h)<d:a.Y>s.Y==a.Y<h.Y?n.Clipper.DistanceFromLineSqrd(a,s,h)<d:n.Clipper.DistanceFromLineSqrd(h,s,a)<d},n.Clipper.PointsAreClose=function(s,a,h){var d=s.X-a.X,g=s.Y-a.Y;return d*d+g*g<=h},n.Clipper.ExcludeOp=function(s){var a=s.Prev;return a.Next=s.Next,s.Next.Prev=a,a.Idx=0,a},n.Clipper.CleanPolygon=function(s,a){typeof a>"u"&&(a=1.415);var h=s.length;if(h===0)return new Array;for(var d=new Array(h),g=0;g<h;++g)d[g]=new n.OutPt;for(var g=0;g<h;++g)d[g].Pt=s[g],d[g].Next=d[(g+1)%h],d[g].Next.Prev=d[g],d[g].Idx=0;for(var b=a*a,C=d[0];C.Idx===0&&C.Next!==C.Prev;)n.Clipper.PointsAreClose(C.Pt,C.Prev.Pt,b)?(C=n.Clipper.ExcludeOp(C),h--):n.Clipper.PointsAreClose(C.Prev.Pt,C.Next.Pt,b)?(n.Clipper.ExcludeOp(C.Next),C=n.Clipper.ExcludeOp(C),h-=2):n.Clipper.SlopesNearCollinear(C.Prev.Pt,C.Pt,C.Next.Pt,b)?(C=n.Clipper.ExcludeOp(C),h--):(C.Idx=1,C=C.Next);h<3&&(h=0);for(var G=new Array(h),g=0;g<h;++g)G[g]=new n.IntPoint1(C.Pt),C=C.Next;return d=null,G},n.Clipper.CleanPolygons=function(s,a){for(var h=new Array(s.length),d=0,g=s.length;d<g;d++)h[d]=n.Clipper.CleanPolygon(s[d],a);return h},n.Clipper.Minkowski=function(s,a,h,d){var g=d?1:0,b=s.length,C=a.length,G=new Array;if(h)for(var X=0;X<C;X++){for(var it=new Array(b),xt=0,pt=s.length,Ot=s[xt];xt<pt;xt++,Ot=s[xt])it[xt]=new n.IntPoint2(a[X].X+Ot.X,a[X].Y+Ot.Y);G.push(it)}else for(var X=0;X<C;X++){for(var it=new Array(b),xt=0,pt=s.length,Ot=s[xt];xt<pt;xt++,Ot=s[xt])it[xt]=new n.IntPoint2(a[X].X-Ot.X,a[X].Y-Ot.Y);G.push(it)}for(var Kt=new Array,X=0;X<C-1+g;X++)for(var xt=0;xt<b;xt++){var le=new Array;le.push(G[X%C][xt%b]),le.push(G[(X+1)%C][xt%b]),le.push(G[(X+1)%C][(xt+1)%b]),le.push(G[X%C][(xt+1)%b]),n.Clipper.Orientation(le)||le.reverse(),Kt.push(le)}return Kt},n.Clipper.MinkowskiSum=function(s,a,h){if(a[0]instanceof Array){for(var g=a,C=new n.Paths,b=new n.Clipper,G=0;G<g.length;++G){var X=n.Clipper.Minkowski(s,g[G],!0,h);if(b.AddPaths(X,n.PolyType.ptSubject,!0),h){var d=n.Clipper.TranslatePath(g[G],s[0]);b.AddPath(d,n.PolyType.ptClip,!0)}}return b.Execute(n.ClipType.ctUnion,C,n.PolyFillType.pftNonZero,n.PolyFillType.pftNonZero),C}else{var d=a,g=n.Clipper.Minkowski(s,d,!0,h),b=new n.Clipper;return b.AddPaths(g,n.PolyType.ptSubject,!0),b.Execute(n.ClipType.ctUnion,g,n.PolyFillType.pftNonZero,n.PolyFillType.pftNonZero),g}},n.Clipper.TranslatePath=function(s,a){for(var h=new n.Path,d=0;d<s.length;d++)h.push(new n.IntPoint2(s[d].X+a.X,s[d].Y+a.Y));return h},n.Clipper.MinkowskiDiff=function(s,a){var h=n.Clipper.Minkowski(s,a,!1,!0),d=new n.Clipper;return d.AddPaths(h,n.PolyType.ptSubject,!0),d.Execute(n.ClipType.ctUnion,h,n.PolyFillType.pftNonZero,n.PolyFillType.pftNonZero),h},n.Clipper.PolyTreeToPaths=function(s){var a=new Array;return n.Clipper.AddPolyNodeToPaths(s,n.Clipper.NodeType.ntAny,a),a},n.Clipper.AddPolyNodeToPaths=function(s,a,h){var d=!0;switch(a){case n.Clipper.NodeType.ntOpen:return;case n.Clipper.NodeType.ntClosed:d=!s.IsOpen;break;default:break}s.m_polygon.length>0&&d&&h.push(s.m_polygon);for(var g=0,b=s.Childs(),C=b.length,G=b[g];g<C;g++,G=b[g])n.Clipper.AddPolyNodeToPaths(G,a,h)},n.Clipper.OpenPathsFromPolyTree=function(s){for(var a=new n.Paths,h=0,d=s.ChildCount();h<d;h++)s.Childs()[h].IsOpen&&a.push(s.Childs()[h].m_polygon);return a},n.Clipper.ClosedPathsFromPolyTree=function(s){var a=new n.Paths;return n.Clipper.AddPolyNodeToPaths(s,n.Clipper.NodeType.ntClosed,a),a},Di(n.Clipper,n.ClipperBase),n.Clipper.NodeType={ntAny:0,ntOpen:1,ntClosed:2},n.ClipperOffset=function(s,a){typeof s>"u"&&(s=2),typeof a>"u"&&(a=n.ClipperOffset.def_arc_tolerance),this.m_destPolys=new n.Paths,this.m_srcPoly=new n.Path,this.m_destPoly=new n.Path,this.m_normals=new Array,this.m_delta=0,this.m_sinA=0,this.m_sin=0,this.m_cos=0,this.m_miterLim=0,this.m_StepsPerRad=0,this.m_lowest=new n.IntPoint0,this.m_polyNodes=new n.PolyNode,this.MiterLimit=s,this.ArcTolerance=a,this.m_lowest.X=-1},n.ClipperOffset.two_pi=6.28318530717959,n.ClipperOffset.def_arc_tolerance=.25,n.ClipperOffset.prototype.Clear=function(){n.Clear(this.m_polyNodes.Childs()),this.m_lowest.X=-1},n.ClipperOffset.Round=n.Clipper.Round,n.ClipperOffset.prototype.AddPath=function(s,a,h){var d=s.length-1;if(!(d<0)){var g=new n.PolyNode;if(g.m_jointype=a,g.m_endtype=h,h===n.EndType.etClosedLine||h===n.EndType.etClosedPolygon)for(;d>0&&n.IntPoint.op_Equality(s[0],s[d]);)d--;g.m_polygon.push(s[0]);for(var b=0,C=0,G=1;G<=d;G++)n.IntPoint.op_Inequality(g.m_polygon[b],s[G])&&(b++,g.m_polygon.push(s[G]),(s[G].Y>g.m_polygon[C].Y||s[G].Y===g.m_polygon[C].Y&&s[G].X<g.m_polygon[C].X)&&(C=b));if(!(h===n.EndType.etClosedPolygon&&b<2)&&(this.m_polyNodes.AddChild(g),h===n.EndType.etClosedPolygon))if(this.m_lowest.X<0)this.m_lowest=new n.IntPoint2(this.m_polyNodes.ChildCount()-1,C);else{var X=this.m_polyNodes.Childs()[this.m_lowest.X].m_polygon[this.m_lowest.Y];(g.m_polygon[C].Y>X.Y||g.m_polygon[C].Y===X.Y&&g.m_polygon[C].X<X.X)&&(this.m_lowest=new n.IntPoint2(this.m_polyNodes.ChildCount()-1,C))}}},n.ClipperOffset.prototype.AddPaths=function(s,a,h){for(var d=0,g=s.length;d<g;d++)this.AddPath(s[d],a,h)},n.ClipperOffset.prototype.FixOrientations=function(){if(this.m_lowest.X>=0&&!n.Clipper.Orientation(this.m_polyNodes.Childs()[this.m_lowest.X].m_polygon))for(var s=0;s<this.m_polyNodes.ChildCount();s++){var a=this.m_polyNodes.Childs()[s];(a.m_endtype===n.EndType.etClosedPolygon||a.m_endtype===n.EndType.etClosedLine&&n.Clipper.Orientation(a.m_polygon))&&a.m_polygon.reverse()}else for(var s=0;s<this.m_polyNodes.ChildCount();s++){var a=this.m_polyNodes.Childs()[s];a.m_endtype===n.EndType.etClosedLine&&!n.Clipper.Orientation(a.m_polygon)&&a.m_polygon.reverse()}},n.ClipperOffset.GetUnitNormal=function(s,a){var h=a.X-s.X,d=a.Y-s.Y;if(h===0&&d===0)return new n.DoublePoint2(0,0);var g=1/Math.sqrt(h*h+d*d);return h*=g,d*=g,new n.DoublePoint2(d,-h)},n.ClipperOffset.prototype.DoOffset=function(s){if(this.m_destPolys=new Array,this.m_delta=s,n.ClipperBase.near_zero(s)){for(var a=0;a<this.m_polyNodes.ChildCount();a++){var h=this.m_polyNodes.Childs()[a];h.m_endtype===n.EndType.etClosedPolygon&&this.m_destPolys.push(h.m_polygon)}return}this.MiterLimit>2?this.m_miterLim=2/(this.MiterLimit*this.MiterLimit):this.m_miterLim=.5;var d;this.ArcTolerance<=0?d=n.ClipperOffset.def_arc_tolerance:this.ArcTolerance>Math.abs(s)*n.ClipperOffset.def_arc_tolerance?d=Math.abs(s)*n.ClipperOffset.def_arc_tolerance:d=this.ArcTolerance;var g=3.14159265358979/Math.acos(1-d/Math.abs(s));this.m_sin=Math.sin(n.ClipperOffset.two_pi/g),this.m_cos=Math.cos(n.ClipperOffset.two_pi/g),this.m_StepsPerRad=g/n.ClipperOffset.two_pi,s<0&&(this.m_sin=-this.m_sin);for(var a=0;a<this.m_polyNodes.ChildCount();a++){var h=this.m_polyNodes.Childs()[a];this.m_srcPoly=h.m_polygon;var b=this.m_srcPoly.length;if(!(b===0||s<=0&&(b<3||h.m_endtype!==n.EndType.etClosedPolygon))){if(this.m_destPoly=new Array,b===1){if(h.m_jointype===n.JoinType.jtRound)for(var C=1,G=0,X=1;X<=g;X++){this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[0].X+C*s),n.ClipperOffset.Round(this.m_srcPoly[0].Y+G*s)));var it=C;C=C*this.m_cos-this.m_sin*G,G=it*this.m_sin+G*this.m_cos}else for(var C=-1,G=-1,X=0;X<4;++X)this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[0].X+C*s),n.ClipperOffset.Round(this.m_srcPoly[0].Y+G*s))),C<0?C=1:G<0?G=1:C=-1;this.m_destPolys.push(this.m_destPoly);continue}this.m_normals.length=0;for(var X=0;X<b-1;X++)this.m_normals.push(n.ClipperOffset.GetUnitNormal(this.m_srcPoly[X],this.m_srcPoly[X+1]));if(h.m_endtype===n.EndType.etClosedLine||h.m_endtype===n.EndType.etClosedPolygon?this.m_normals.push(n.ClipperOffset.GetUnitNormal(this.m_srcPoly[b-1],this.m_srcPoly[0])):this.m_normals.push(new n.DoublePoint1(this.m_normals[b-2])),h.m_endtype===n.EndType.etClosedPolygon){for(var xt=b-1,X=0;X<b;X++)xt=this.OffsetPoint(X,xt,h.m_jointype);this.m_destPolys.push(this.m_destPoly)}else if(h.m_endtype===n.EndType.etClosedLine){for(var xt=b-1,X=0;X<b;X++)xt=this.OffsetPoint(X,xt,h.m_jointype);this.m_destPolys.push(this.m_destPoly),this.m_destPoly=new Array;for(var pt=this.m_normals[b-1],X=b-1;X>0;X--)this.m_normals[X]=new n.DoublePoint2(-this.m_normals[X-1].X,-this.m_normals[X-1].Y);this.m_normals[0]=new n.DoublePoint2(-pt.X,-pt.Y),xt=0;for(var X=b-1;X>=0;X--)xt=this.OffsetPoint(X,xt,h.m_jointype);this.m_destPolys.push(this.m_destPoly)}else{for(var xt=0,X=1;X<b-1;++X)xt=this.OffsetPoint(X,xt,h.m_jointype);var Ot;if(h.m_endtype===n.EndType.etOpenButt){var X=b-1;Ot=new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[X].X+this.m_normals[X].X*s),n.ClipperOffset.Round(this.m_srcPoly[X].Y+this.m_normals[X].Y*s)),this.m_destPoly.push(Ot),Ot=new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[X].X-this.m_normals[X].X*s),n.ClipperOffset.Round(this.m_srcPoly[X].Y-this.m_normals[X].Y*s)),this.m_destPoly.push(Ot)}else{var X=b-1;xt=b-2,this.m_sinA=0,this.m_normals[X]=new n.DoublePoint2(-this.m_normals[X].X,-this.m_normals[X].Y),h.m_endtype===n.EndType.etOpenSquare?this.DoSquare(X,xt):this.DoRound(X,xt)}for(var X=b-1;X>0;X--)this.m_normals[X]=new n.DoublePoint2(-this.m_normals[X-1].X,-this.m_normals[X-1].Y);this.m_normals[0]=new n.DoublePoint2(-this.m_normals[1].X,-this.m_normals[1].Y),xt=b-1;for(var X=xt-1;X>0;--X)xt=this.OffsetPoint(X,xt,h.m_jointype);h.m_endtype===n.EndType.etOpenButt?(Ot=new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[0].X-this.m_normals[0].X*s),n.ClipperOffset.Round(this.m_srcPoly[0].Y-this.m_normals[0].Y*s)),this.m_destPoly.push(Ot),Ot=new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[0].X+this.m_normals[0].X*s),n.ClipperOffset.Round(this.m_srcPoly[0].Y+this.m_normals[0].Y*s)),this.m_destPoly.push(Ot)):(xt=1,this.m_sinA=0,h.m_endtype===n.EndType.etOpenSquare?this.DoSquare(0,1):this.DoRound(0,1)),this.m_destPolys.push(this.m_destPoly)}}}},n.ClipperOffset.prototype.Execute=function(){var s=arguments,a=s[0]instanceof n.PolyTree;if(a){var h=s[0],d=s[1];h.Clear(),this.FixOrientations(),this.DoOffset(d);var g=new n.Clipper(0);if(g.AddPaths(this.m_destPolys,n.PolyType.ptSubject,!0),d>0)g.Execute(n.ClipType.ctUnion,h,n.PolyFillType.pftPositive,n.PolyFillType.pftPositive);else{var b=n.Clipper.GetBounds(this.m_destPolys),C=new n.Path;if(C.push(new n.IntPoint2(b.left-10,b.bottom+10)),C.push(new n.IntPoint2(b.right+10,b.bottom+10)),C.push(new n.IntPoint2(b.right+10,b.top-10)),C.push(new n.IntPoint2(b.left-10,b.top-10)),g.AddPath(C,n.PolyType.ptSubject,!0),g.ReverseSolution=!0,g.Execute(n.ClipType.ctUnion,h,n.PolyFillType.pftNegative,n.PolyFillType.pftNegative),h.ChildCount()===1&&h.Childs()[0].ChildCount()>0){var G=h.Childs()[0];h.Childs()[0]=G.Childs()[0],h.Childs()[0].m_Parent=h;for(var X=1;X<G.ChildCount();X++)h.AddChild(G.Childs()[X])}else h.Clear()}}else{var h=s[0],d=s[1];n.Clear(h),this.FixOrientations(),this.DoOffset(d);var g=new n.Clipper(0);if(g.AddPaths(this.m_destPolys,n.PolyType.ptSubject,!0),d>0)g.Execute(n.ClipType.ctUnion,h,n.PolyFillType.pftPositive,n.PolyFillType.pftPositive);else{var b=n.Clipper.GetBounds(this.m_destPolys),C=new n.Path;C.push(new n.IntPoint2(b.left-10,b.bottom+10)),C.push(new n.IntPoint2(b.right+10,b.bottom+10)),C.push(new n.IntPoint2(b.right+10,b.top-10)),C.push(new n.IntPoint2(b.left-10,b.top-10)),g.AddPath(C,n.PolyType.ptSubject,!0),g.ReverseSolution=!0,g.Execute(n.ClipType.ctUnion,h,n.PolyFillType.pftNegative,n.PolyFillType.pftNegative),h.length>0&&h.splice(0,1)}}},n.ClipperOffset.prototype.OffsetPoint=function(s,a,h){if(this.m_sinA=this.m_normals[a].X*this.m_normals[s].Y-this.m_normals[s].X*this.m_normals[a].Y,Math.abs(this.m_sinA*this.m_delta)<1){var d=this.m_normals[a].X*this.m_normals[s].X+this.m_normals[s].Y*this.m_normals[a].Y;if(d>0)return this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_normals[a].X*this.m_delta),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_normals[a].Y*this.m_delta))),a}else this.m_sinA>1?this.m_sinA=1:this.m_sinA<-1&&(this.m_sinA=-1);if(this.m_sinA*this.m_delta<0)this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_normals[a].X*this.m_delta),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_normals[a].Y*this.m_delta))),this.m_destPoly.push(new n.IntPoint1(this.m_srcPoly[s])),this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_normals[s].X*this.m_delta),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_normals[s].Y*this.m_delta)));else switch(h){case n.JoinType.jtMiter:{var g=1+(this.m_normals[s].X*this.m_normals[a].X+this.m_normals[s].Y*this.m_normals[a].Y);g>=this.m_miterLim?this.DoMiter(s,a,g):this.DoSquare(s,a);break}case n.JoinType.jtSquare:this.DoSquare(s,a);break;case n.JoinType.jtRound:this.DoRound(s,a);break}return a=s,a},n.ClipperOffset.prototype.DoSquare=function(s,a){var h=Math.tan(Math.atan2(this.m_sinA,this.m_normals[a].X*this.m_normals[s].X+this.m_normals[a].Y*this.m_normals[s].Y)/4);this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_delta*(this.m_normals[a].X-this.m_normals[a].Y*h)),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_delta*(this.m_normals[a].Y+this.m_normals[a].X*h)))),this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_delta*(this.m_normals[s].X+this.m_normals[s].Y*h)),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_delta*(this.m_normals[s].Y-this.m_normals[s].X*h))))},n.ClipperOffset.prototype.DoMiter=function(s,a,h){var d=this.m_delta/h;this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+(this.m_normals[a].X+this.m_normals[s].X)*d),n.ClipperOffset.Round(this.m_srcPoly[s].Y+(this.m_normals[a].Y+this.m_normals[s].Y)*d)))},n.ClipperOffset.prototype.DoRound=function(s,a){for(var h=Math.atan2(this.m_sinA,this.m_normals[a].X*this.m_normals[s].X+this.m_normals[a].Y*this.m_normals[s].Y),d=Math.max(n.Cast_Int32(n.ClipperOffset.Round(this.m_StepsPerRad*Math.abs(h))),1),g=this.m_normals[a].X,b=this.m_normals[a].Y,C,G=0;G<d;++G)this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+g*this.m_delta),n.ClipperOffset.Round(this.m_srcPoly[s].Y+b*this.m_delta))),C=g,g=g*this.m_cos-this.m_sin*b,b=C*this.m_sin+b*this.m_cos;this.m_destPoly.push(new n.IntPoint2(n.ClipperOffset.Round(this.m_srcPoly[s].X+this.m_normals[s].X*this.m_delta),n.ClipperOffset.Round(this.m_srcPoly[s].Y+this.m_normals[s].Y*this.m_delta)))},n.Error=function(s){try{throw new Error(s)}catch(a){alert(a.message)}},n.JS={},n.JS.AreaOfPolygon=function(s,a){return a||(a=1),n.Clipper.Area(s)/(a*a)},n.JS.AreaOfPolygons=function(s,a){a||(a=1);for(var h=0,d=0;d<s.length;d++)h+=n.Clipper.Area(s[d]);return h/(a*a)},n.JS.BoundsOfPath=function(s,a){return n.JS.BoundsOfPaths([s],a)},n.JS.BoundsOfPaths=function(s,a){a||(a=1);var h=n.Clipper.GetBounds(s);return h.left/=a,h.bottom/=a,h.right/=a,h.top/=a,h},n.JS.Clean=function(d,a){if(!(d instanceof Array))return[];var h=d[0]instanceof Array,d=n.JS.Clone(d);if(typeof a!="number"||a===null)return n.Error("Delta is not a number in Clean()."),d;if(d.length===0||d.length===1&&d[0].length===0||a<0)return d;h||(d=[d]);for(var g=d.length,b,C,G,X,it,xt,pt,Ot=[],Kt=0;Kt<g;Kt++)if(C=d[Kt],b=C.length,b!==0){if(b<3){G=C,Ot.push(G);continue}for(G=C,X=a*a,it=C[0],xt=1,pt=1;pt<b;pt++)(C[pt].X-it.X)*(C[pt].X-it.X)+(C[pt].Y-it.Y)*(C[pt].Y-it.Y)<=X||(G[xt]=C[pt],it=C[pt],xt++);it=C[xt-1],(C[0].X-it.X)*(C[0].X-it.X)+(C[0].Y-it.Y)*(C[0].Y-it.Y)<=X&&xt--,xt<b&&G.splice(xt,b-xt),G.length&&Ot.push(G)}return!h&&Ot.length?Ot=Ot[0]:!h&&Ot.length===0?Ot=[]:h&&Ot.length===0&&(Ot=[[]]),Ot},n.JS.Clone=function(s){if(!(s instanceof Array))return[];if(s.length===0)return[];if(s.length===1&&s[0].length===0)return[[]];var a=s[0]instanceof Array;a||(s=[s]);var h=s.length,d,g,b,C,G=new Array(h);for(g=0;g<h;g++){for(d=s[g].length,C=new Array(d),b=0;b<d;b++)C[b]={X:s[g][b].X,Y:s[g][b].Y};G[g]=C}return a||(G=G[0]),G},n.JS.Lighten=function(s,a){if(!(s instanceof Array))return[];if(typeof a!="number"||a===null)return n.Error("Tolerance is not a number in Lighten()."),n.JS.Clone(s);if(s.length===0||s.length===1&&s[0].length===0||a<0)return n.JS.Clone(s);var h=s[0]instanceof Array;h||(s=[s]);var d,g,b,C,G,X,it,xt,pt,Ot,Kt,le,he,_e,tn,Tn,Ni,su=s.length,ru=a*a,Oi=[];for(d=0;d<su;d++)if(b=s[d],X=b.length,X!==0){for(C=0;C<1e6;C++){for(G=[],X=b.length,b[X-1].X!==b[0].X||b[X-1].Y!==b[0].Y?(le=1,b.push({X:b[0].X,Y:b[0].Y}),X=b.length):le=0,Kt=[],g=0;g<X-2;g++)it=b[g],pt=b[g+1],xt=b[g+2],Tn=it.X,Ni=it.Y,he=xt.X-Tn,_e=xt.Y-Ni,(he!==0||_e!==0)&&(tn=((pt.X-Tn)*he+(pt.Y-Ni)*_e)/(he*he+_e*_e),tn>1?(Tn=xt.X,Ni=xt.Y):tn>0&&(Tn+=he*tn,Ni+=_e*tn)),he=pt.X-Tn,_e=pt.Y-Ni,Ot=he*he+_e*_e,Ot<=ru&&(Kt[g+1]=1,g++);for(G.push({X:b[0].X,Y:b[0].Y}),g=1;g<X-1;g++)Kt[g]||G.push({X:b[g].X,Y:b[g].Y});if(G.push({X:b[X-1].X,Y:b[X-1].Y}),le&&b.pop(),Kt.length)b=G;else break}X=G.length,G[X-1].X===G[0].X&&G[X-1].Y===G[0].Y&&G.pop(),G.length>2&&Oi.push(G)}return h||(Oi=Oi[0]),typeof Oi>"u"&&(Oi=[]),Oi},n.JS.PerimeterOfPath=function(s,a,h){if(typeof s>"u")return 0;var d=Math.sqrt,g=0,b,C,G=0,X=0,it=0,xt=0,pt=s.length;if(pt<2)return 0;for(a&&(s[pt]=s[0],pt++);--pt;)b=s[pt],G=b.X,X=b.Y,C=s[pt-1],it=C.X,xt=C.Y,g+=d((G-it)*(G-it)+(X-xt)*(X-xt));return a&&s.pop(),g/h},n.JS.PerimeterOfPaths=function(s,a,h){h||(h=1);for(var d=0,g=0;g<s.length;g++)d+=n.JS.PerimeterOfPath(s[g],a,h);return d},n.JS.ScaleDownPath=function(s,a){var h,d;for(a||(a=1),h=s.length;h--;)d=s[h],d.X=d.X/a,d.Y=d.Y/a},n.JS.ScaleDownPaths=function(s,a){var h,d,g;for(a||(a=1),h=s.length;h--;)for(d=s[h].length;d--;)g=s[h][d],g.X=g.X/a,g.Y=g.Y/a},n.JS.ScaleUpPath=function(s,a){var h,d,g=Math.round;for(a||(a=1),h=s.length;h--;)d=s[h],d.X=g(d.X*a),d.Y=g(d.Y*a)},n.JS.ScaleUpPaths=function(s,a){var h,d,g,b=Math.round;for(a||(a=1),h=s.length;h--;)for(d=s[h].length;d--;)g=s[h][d],g.X=b(g.X*a),g.Y=b(g.Y*a)},n.ExPolygons=function(){return[]},n.ExPolygon=function(){this.outer=null,this.holes=null},n.JS.AddOuterPolyNodeToExPolygons=function(s,a){var h=new n.ExPolygon;h.outer=s.Contour();var d=s.Childs(),g=d.length;h.holes=new Array(g);var b,C,G,X,it,xt;for(G=0;G<g;G++)for(b=d[G],h.holes[G]=b.Contour(),X=0,it=b.Childs(),xt=it.length;X<xt;X++)C=it[X],n.JS.AddOuterPolyNodeToExPolygons(C,a);a.push(h)},n.JS.ExPolygonsToPaths=function(s){var a,h,d,g,b=new n.Paths;for(a=0,d=s.length;a<d;a++)for(b.push(s[a].outer),h=0,g=s[a].holes.length;h<g;h++)b.push(s[a].holes[h]);return b},n.JS.PolyTreeToExPolygons=function(s){var a=new n.ExPolygons,h,d,g,b;for(d=0,g=s.Childs(),b=g.length;d<b;d++)h=g[d],n.JS.AddOuterPolyNodeToExPolygons(h,a);return a}})()});var Ai={LEFT:0,MIDDLE:1,RIGHT:2,ROTATE:0,DOLLY:1,PAN:2},Pi={ROTATE:0,PAN:1,DOLLY_PAN:2,DOLLY_ROTATE:3},pu=0,vl=1,mu=2;var nh=1,gu=2,Bn=3,ei=0,nn=1,We=2,jn=0,es=1,Ml=2,Sl=3,bl=4,_u=5,di=100,yu=101,xu=102,Tl=103,El=104,vu=200,Mu=201,Su=202,bu=203,la=204,ca=205,Tu=206,Eu=207,wu=208,Au=209,Pu=210,Cu=211,Iu=212,Ru=213,Lu=214,Du=0,Nu=1,Ou=2,Dr=3,Uu=4,Fu=5,Bu=6,zu=7,ih=0,ku=1,Vu=2,Qn=0,Hu=1,Gu=2,Xu=3,Wu=4,Yu=5,qu=6;var sh=300,os=301,as=302,ha=303,ua=304,uo=306,fa=1e3,yn=1001,da=1002,Ke=1003,wl=1004;var Es=1005;var en=1006,Ao=1007;var mi=1008;var ti=1009,Zu=1010,Ju=1011,tl=1012,rh=1013,$n=1014,kn=1015,Os=1016,oh=1017,ah=1018,_i=1020,Ku=1021,xn=1023,$u=1024,ju=1025,yi=1026,ls=1027,Qu=1028,lh=1029,tf=1030,ch=1031,hh=1033,Po=33776,Co=33777,Io=33778,Ro=33779,Al=35840,Pl=35841,Cl=35842,Il=35843,uh=36196,Rl=37492,Ll=37496,Dl=37808,Nl=37809,Ol=37810,Ul=37811,Fl=37812,Bl=37813,zl=37814,kl=37815,Vl=37816,Hl=37817,Gl=37818,Xl=37819,Wl=37820,Yl=37821,Lo=36492,ql=36494,Zl=36495,ef=36283,Jl=36284,Kl=36285,$l=36286;var Nr=2300,Or=2301,Do=2302,jl=2400,Ql=2401,tc=2402;var fh=3e3,xi=3001,nf=3200,sf=3201,dh=0,rf=1,un="",De="srgb",Hn="srgb-linear",el="display-p3",fo="display-p3-linear",Ur="linear",xe="srgb",Fr="rec709",Br="p3";var zn=7680,ph=7681;var mh=517;var ec=519,of=512,af=513,lf=514,gh=515,cf=516,hf=517,uf=518,ff=519,nc=35044;var ic="300 es",pa=1035,Vn=2e3,zr=2001,wn=class{addEventListener(t,e){this._listeners===void 0&&(this._listeners={});let i=this._listeners;i[t]===void 0&&(i[t]=[]),i[t].indexOf(e)===-1&&i[t].push(e)}hasEventListener(t,e){if(this._listeners===void 0)return!1;let i=this._listeners;return i[t]!==void 0&&i[t].indexOf(e)!==-1}removeEventListener(t,e){if(this._listeners===void 0)return;let r=this._listeners[t];if(r!==void 0){let o=r.indexOf(e);o!==-1&&r.splice(o,1)}}dispatchEvent(t){if(this._listeners===void 0)return;let i=this._listeners[t.type];if(i!==void 0){t.target=this;let r=i.slice(0);for(let o=0,c=r.length;o<c;o++)r[o].call(this,t);t.target=null}}},Ge=["00","01","02","03","04","05","06","07","08","09","0a","0b","0c","0d","0e","0f","10","11","12","13","14","15","16","17","18","19","1a","1b","1c","1d","1e","1f","20","21","22","23","24","25","26","27","28","29","2a","2b","2c","2d","2e","2f","30","31","32","33","34","35","36","37","38","39","3a","3b","3c","3d","3e","3f","40","41","42","43","44","45","46","47","48","49","4a","4b","4c","4d","4e","4f","50","51","52","53","54","55","56","57","58","59","5a","5b","5c","5d","5e","5f","60","61","62","63","64","65","66","67","68","69","6a","6b","6c","6d","6e","6f","70","71","72","73","74","75","76","77","78","79","7a","7b","7c","7d","7e","7f","80","81","82","83","84","85","86","87","88","89","8a","8b","8c","8d","8e","8f","90","91","92","93","94","95","96","97","98","99","9a","9b","9c","9d","9e","9f","a0","a1","a2","a3","a4","a5","a6","a7","a8","a9","aa","ab","ac","ad","ae","af","b0","b1","b2","b3","b4","b5","b6","b7","b8","b9","ba","bb","bc","bd","be","bf","c0","c1","c2","c3","c4","c5","c6","c7","c8","c9","ca","cb","cc","cd","ce","cf","d0","d1","d2","d3","d4","d5","d6","d7","d8","d9","da","db","dc","dd","de","df","e0","e1","e2","e3","e4","e5","e6","e7","e8","e9","ea","eb","ec","ed","ee","ef","f0","f1","f2","f3","f4","f5","f6","f7","f8","f9","fa","fb","fc","fd","fe","ff"],sc=1234567,ns=Math.PI/180,Us=180/Math.PI;function Ci(){let n=Math.random()*4294967295|0,t=Math.random()*4294967295|0,e=Math.random()*4294967295|0,i=Math.random()*4294967295|0;return(Ge[n&255]+Ge[n>>8&255]+Ge[n>>16&255]+Ge[n>>24&255]+"-"+Ge[t&255]+Ge[t>>8&255]+"-"+Ge[t>>16&15|64]+Ge[t>>24&255]+"-"+Ge[e&63|128]+Ge[e>>8&255]+"-"+Ge[e>>16&255]+Ge[e>>24&255]+Ge[i&255]+Ge[i>>8&255]+Ge[i>>16&255]+Ge[i>>24&255]).toLowerCase()}function ze(n,t,e){return Math.max(t,Math.min(e,n))}function nl(n,t){return(n%t+t)%t}function df(n,t,e,i,r){return i+(n-t)*(r-i)/(e-t)}function pf(n,t,e){return n!==t?(e-n)/(t-n):0}function Is(n,t,e){return(1-e)*n+e*t}function mf(n,t,e,i){return Is(n,t,1-Math.exp(-e*i))}function gf(n,t=1){return t-Math.abs(nl(n,t*2)-t)}function _f(n,t,e){return n<=t?0:n>=e?1:(n=(n-t)/(e-t),n*n*(3-2*n))}function yf(n,t,e){return n<=t?0:n>=e?1:(n=(n-t)/(e-t),n*n*n*(n*(n*6-15)+10))}function xf(n,t){return n+Math.floor(Math.random()*(t-n+1))}function vf(n,t){return n+Math.random()*(t-n)}function Mf(n){return n*(.5-Math.random())}function Sf(n){n!==void 0&&(sc=n);let t=sc+=1831565813;return t=Math.imul(t^t>>>15,t|1),t^=t+Math.imul(t^t>>>7,t|61),((t^t>>>14)>>>0)/4294967296}function bf(n){return n*ns}function Tf(n){return n*Us}function ma(n){return(n&n-1)===0&&n!==0}function Ef(n){return Math.pow(2,Math.ceil(Math.log(n)/Math.LN2))}function kr(n){return Math.pow(2,Math.floor(Math.log(n)/Math.LN2))}function wf(n,t,e,i,r){let o=Math.cos,c=Math.sin,l=o(e/2),u=c(e/2),f=o((t+i)/2),p=c((t+i)/2),m=o((t-i)/2),_=c((t-i)/2),v=o((i-t)/2),M=c((i-t)/2);switch(r){case"XYX":n.set(l*p,u*m,u*_,l*f);break;case"YZY":n.set(u*_,l*p,u*m,l*f);break;case"ZXZ":n.set(u*m,u*_,l*p,l*f);break;case"XZX":n.set(l*p,u*M,u*v,l*f);break;case"YXY":n.set(u*v,l*p,u*M,l*f);break;case"ZYZ":n.set(u*M,u*v,l*p,l*f);break;default:console.warn("THREE.MathUtils: .setQuaternionFromProperEuler() encountered an unknown order: "+r)}}function $i(n,t){switch(t.constructor){case Float32Array:return n;case Uint32Array:return n/4294967295;case Uint16Array:return n/65535;case Uint8Array:return n/255;case Int32Array:return Math.max(n/2147483647,-1);case Int16Array:return Math.max(n/32767,-1);case Int8Array:return Math.max(n/127,-1);default:throw new Error("Invalid component type.")}}function Ze(n,t){switch(t.constructor){case Float32Array:return n;case Uint32Array:return Math.round(n*4294967295);case Uint16Array:return Math.round(n*65535);case Uint8Array:return Math.round(n*255);case Int32Array:return Math.round(n*2147483647);case Int16Array:return Math.round(n*32767);case Int8Array:return Math.round(n*127);default:throw new Error("Invalid component type.")}}var Zs={DEG2RAD:ns,RAD2DEG:Us,generateUUID:Ci,clamp:ze,euclideanModulo:nl,mapLinear:df,inverseLerp:pf,lerp:Is,damp:mf,pingpong:gf,smoothstep:_f,smootherstep:yf,randInt:xf,randFloat:vf,randFloatSpread:Mf,seededRandom:Sf,degToRad:bf,radToDeg:Tf,isPowerOfTwo:ma,ceilPowerOfTwo:Ef,floorPowerOfTwo:kr,setQuaternionFromProperEuler:wf,normalize:Ze,denormalize:$i},bt=class n{constructor(t=0,e=0){n.prototype.isVector2=!0,this.x=t,this.y=e}get width(){return this.x}set width(t){this.x=t}get height(){return this.y}set height(t){this.y=t}set(t,e){return this.x=t,this.y=e,this}setScalar(t){return this.x=t,this.y=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;default:throw new Error("index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;default:throw new Error("index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y)}copy(t){return this.x=t.x,this.y=t.y,this}add(t){return this.x+=t.x,this.y+=t.y,this}addScalar(t){return this.x+=t,this.y+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this}subScalar(t){return this.x-=t,this.y-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this}multiply(t){return this.x*=t.x,this.y*=t.y,this}multiplyScalar(t){return this.x*=t,this.y*=t,this}divide(t){return this.x/=t.x,this.y/=t.y,this}divideScalar(t){return this.multiplyScalar(1/t)}applyMatrix3(t){let e=this.x,i=this.y,r=t.elements;return this.x=r[0]*e+r[3]*i+r[6],this.y=r[1]*e+r[4]*i+r[7],this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this}clamp(t,e){return this.x=Math.max(t.x,Math.min(e.x,this.x)),this.y=Math.max(t.y,Math.min(e.y,this.y)),this}clampScalar(t,e){return this.x=Math.max(t,Math.min(e,this.x)),this.y=Math.max(t,Math.min(e,this.y)),this}clampLength(t,e){let i=this.length();return this.divideScalar(i||1).multiplyScalar(Math.max(t,Math.min(e,i)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(t){return this.x*t.x+this.y*t.y}cross(t){return this.x*t.y-this.y*t.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let i=this.dot(t)/e;return Math.acos(ze(i,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,i=this.y-t.y;return e*e+i*i}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this}lerpVectors(t,e,i){return this.x=t.x+(e.x-t.x)*i,this.y=t.y+(e.y-t.y)*i,this}equals(t){return t.x===this.x&&t.y===this.y}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this}rotateAround(t,e){let i=Math.cos(e),r=Math.sin(e),o=this.x-t.x,c=this.y-t.y;return this.x=o*i-c*r+t.x,this.y=o*r+c*i+t.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}},ce=class n{constructor(t,e,i,r,o,c,l,u,f){n.prototype.isMatrix3=!0,this.elements=[1,0,0,0,1,0,0,0,1],t!==void 0&&this.set(t,e,i,r,o,c,l,u,f)}set(t,e,i,r,o,c,l,u,f){let p=this.elements;return p[0]=t,p[1]=r,p[2]=l,p[3]=e,p[4]=o,p[5]=u,p[6]=i,p[7]=c,p[8]=f,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(t){let e=this.elements,i=t.elements;return e[0]=i[0],e[1]=i[1],e[2]=i[2],e[3]=i[3],e[4]=i[4],e[5]=i[5],e[6]=i[6],e[7]=i[7],e[8]=i[8],this}extractBasis(t,e,i){return t.setFromMatrix3Column(this,0),e.setFromMatrix3Column(this,1),i.setFromMatrix3Column(this,2),this}setFromMatrix4(t){let e=t.elements;return this.set(e[0],e[4],e[8],e[1],e[5],e[9],e[2],e[6],e[10]),this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let i=t.elements,r=e.elements,o=this.elements,c=i[0],l=i[3],u=i[6],f=i[1],p=i[4],m=i[7],_=i[2],v=i[5],M=i[8],T=r[0],y=r[3],x=r[6],L=r[1],S=r[4],I=r[7],H=r[2],F=r[5],B=r[8];return o[0]=c*T+l*L+u*H,o[3]=c*y+l*S+u*F,o[6]=c*x+l*I+u*B,o[1]=f*T+p*L+m*H,o[4]=f*y+p*S+m*F,o[7]=f*x+p*I+m*B,o[2]=_*T+v*L+M*H,o[5]=_*y+v*S+M*F,o[8]=_*x+v*I+M*B,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[3]*=t,e[6]*=t,e[1]*=t,e[4]*=t,e[7]*=t,e[2]*=t,e[5]*=t,e[8]*=t,this}determinant(){let t=this.elements,e=t[0],i=t[1],r=t[2],o=t[3],c=t[4],l=t[5],u=t[6],f=t[7],p=t[8];return e*c*p-e*l*f-i*o*p+i*l*u+r*o*f-r*c*u}invert(){let t=this.elements,e=t[0],i=t[1],r=t[2],o=t[3],c=t[4],l=t[5],u=t[6],f=t[7],p=t[8],m=p*c-l*f,_=l*u-p*o,v=f*o-c*u,M=e*m+i*_+r*v;if(M===0)return this.set(0,0,0,0,0,0,0,0,0);let T=1/M;return t[0]=m*T,t[1]=(r*f-p*i)*T,t[2]=(l*i-r*c)*T,t[3]=_*T,t[4]=(p*e-r*u)*T,t[5]=(r*o-l*e)*T,t[6]=v*T,t[7]=(i*u-f*e)*T,t[8]=(c*e-i*o)*T,this}transpose(){let t,e=this.elements;return t=e[1],e[1]=e[3],e[3]=t,t=e[2],e[2]=e[6],e[6]=t,t=e[5],e[5]=e[7],e[7]=t,this}getNormalMatrix(t){return this.setFromMatrix4(t).invert().transpose()}transposeIntoArray(t){let e=this.elements;return t[0]=e[0],t[1]=e[3],t[2]=e[6],t[3]=e[1],t[4]=e[4],t[5]=e[7],t[6]=e[2],t[7]=e[5],t[8]=e[8],this}setUvTransform(t,e,i,r,o,c,l){let u=Math.cos(o),f=Math.sin(o);return this.set(i*u,i*f,-i*(u*c+f*l)+c+t,-r*f,r*u,-r*(-f*c+u*l)+l+e,0,0,1),this}scale(t,e){return this.premultiply(No.makeScale(t,e)),this}rotate(t){return this.premultiply(No.makeRotation(-t)),this}translate(t,e){return this.premultiply(No.makeTranslation(t,e)),this}makeTranslation(t,e){return t.isVector2?this.set(1,0,t.x,0,1,t.y,0,0,1):this.set(1,0,t,0,1,e,0,0,1),this}makeRotation(t){let e=Math.cos(t),i=Math.sin(t);return this.set(e,-i,0,i,e,0,0,0,1),this}makeScale(t,e){return this.set(t,0,0,0,e,0,0,0,1),this}equals(t){let e=this.elements,i=t.elements;for(let r=0;r<9;r++)if(e[r]!==i[r])return!1;return!0}fromArray(t,e=0){for(let i=0;i<9;i++)this.elements[i]=t[i+e];return this}toArray(t=[],e=0){let i=this.elements;return t[e]=i[0],t[e+1]=i[1],t[e+2]=i[2],t[e+3]=i[3],t[e+4]=i[4],t[e+5]=i[5],t[e+6]=i[6],t[e+7]=i[7],t[e+8]=i[8],t}clone(){return new this.constructor().fromArray(this.elements)}},No=new ce;function _h(n){for(let t=n.length-1;t>=0;--t)if(n[t]>=65535)return!0;return!1}function Vr(n){return document.createElementNS("http://www.w3.org/1999/xhtml",n)}function Af(){let n=Vr("canvas");return n.style.display="block",n}var rc={};function is(n){n in rc||(rc[n]=!0,console.warn(n))}var oc=new ce().set(.8224621,.177538,0,.0331941,.9668058,0,.0170827,.0723974,.9105199),ac=new ce().set(1.2249401,-.2249404,0,-.0420569,1.0420571,0,-.0196376,-.0786361,1.0982735),sr={[Hn]:{transfer:Ur,primaries:Fr,toReference:n=>n,fromReference:n=>n},[De]:{transfer:xe,primaries:Fr,toReference:n=>n.convertSRGBToLinear(),fromReference:n=>n.convertLinearToSRGB()},[fo]:{transfer:Ur,primaries:Br,toReference:n=>n.applyMatrix3(ac),fromReference:n=>n.applyMatrix3(oc)},[el]:{transfer:xe,primaries:Br,toReference:n=>n.convertSRGBToLinear().applyMatrix3(ac),fromReference:n=>n.applyMatrix3(oc).convertLinearToSRGB()}},Pf=new Set([Hn,fo]),me={enabled:!0,_workingColorSpace:Hn,get workingColorSpace(){return this._workingColorSpace},set workingColorSpace(n){if(!Pf.has(n))throw new Error(`Unsupported working color space, "${n}".`);this._workingColorSpace=n},convert:function(n,t,e){if(this.enabled===!1||t===e||!t||!e)return n;let i=sr[t].toReference,r=sr[e].fromReference;return r(i(n))},fromWorkingColorSpace:function(n,t){return this.convert(n,this._workingColorSpace,t)},toWorkingColorSpace:function(n,t){return this.convert(n,t,this._workingColorSpace)},getPrimaries:function(n){return sr[n].primaries},getTransfer:function(n){return n===un?Ur:sr[n].transfer}};function ss(n){return n<.04045?n*.0773993808:Math.pow(n*.9478672986+.0521327014,2.4)}function Oo(n){return n<.0031308?n*12.92:1.055*Math.pow(n,.41666)-.055}var Ui,Hr=class{static getDataURL(t){if(/^data:/i.test(t.src)||typeof HTMLCanvasElement>"u")return t.src;let e;if(t instanceof HTMLCanvasElement)e=t;else{Ui===void 0&&(Ui=Vr("canvas")),Ui.width=t.width,Ui.height=t.height;let i=Ui.getContext("2d");t instanceof ImageData?i.putImageData(t,0,0):i.drawImage(t,0,0,t.width,t.height),e=Ui}return e.width>2048||e.height>2048?(console.warn("THREE.ImageUtils.getDataURL: Image converted to jpg for performance reasons",t),e.toDataURL("image/jpeg",.6)):e.toDataURL("image/png")}static sRGBToLinear(t){if(typeof HTMLImageElement<"u"&&t instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&t instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&t instanceof ImageBitmap){let e=Vr("canvas");e.width=t.width,e.height=t.height;let i=e.getContext("2d");i.drawImage(t,0,0,t.width,t.height);let r=i.getImageData(0,0,t.width,t.height),o=r.data;for(let c=0;c<o.length;c++)o[c]=ss(o[c]/255)*255;return i.putImageData(r,0,0),e}else if(t.data){let e=t.data.slice(0);for(let i=0;i<e.length;i++)e instanceof Uint8Array||e instanceof Uint8ClampedArray?e[i]=Math.floor(ss(e[i]/255)*255):e[i]=ss(e[i]);return{data:e,width:t.width,height:t.height}}else return console.warn("THREE.ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied."),t}},Cf=0,Gr=class{constructor(t=null){this.isSource=!0,Object.defineProperty(this,"id",{value:Cf++}),this.uuid=Ci(),this.data=t,this.dataReady=!0,this.version=0}set needsUpdate(t){t===!0&&this.version++}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.images[this.uuid]!==void 0)return t.images[this.uuid];let i={uuid:this.uuid,url:""},r=this.data;if(r!==null){let o;if(Array.isArray(r)){o=[];for(let c=0,l=r.length;c<l;c++)r[c].isDataTexture?o.push(Uo(r[c].image)):o.push(Uo(r[c]))}else o=Uo(r);i.url=o}return e||(t.images[this.uuid]=i),i}};function Uo(n){return typeof HTMLImageElement<"u"&&n instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&n instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&n instanceof ImageBitmap?Hr.getDataURL(n):n.data?{data:Array.from(n.data),width:n.width,height:n.height,type:n.data.constructor.name}:(console.warn("THREE.Texture: Unable to serialize Texture."),{})}var If=0,fn=class n extends wn{constructor(t=n.DEFAULT_IMAGE,e=n.DEFAULT_MAPPING,i=yn,r=yn,o=en,c=mi,l=xn,u=ti,f=n.DEFAULT_ANISOTROPY,p=un){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:If++}),this.uuid=Ci(),this.name="",this.source=new Gr(t),this.mipmaps=[],this.mapping=e,this.channel=0,this.wrapS=i,this.wrapT=r,this.magFilter=o,this.minFilter=c,this.anisotropy=f,this.format=l,this.internalFormat=null,this.type=u,this.offset=new bt(0,0),this.repeat=new bt(1,1),this.center=new bt(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new ce,this.generateMipmaps=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,typeof p=="string"?this.colorSpace=p:(is("THREE.Texture: Property .encoding has been replaced by .colorSpace."),this.colorSpace=p===xi?De:un),this.userData={},this.version=0,this.onUpdate=null,this.isRenderTargetTexture=!1,this.needsPMREMUpdate=!1}get image(){return this.source.data}set image(t=null){this.source.data=t}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}clone(){return new this.constructor().copy(this)}copy(t){return this.name=t.name,this.source=t.source,this.mipmaps=t.mipmaps.slice(0),this.mapping=t.mapping,this.channel=t.channel,this.wrapS=t.wrapS,this.wrapT=t.wrapT,this.magFilter=t.magFilter,this.minFilter=t.minFilter,this.anisotropy=t.anisotropy,this.format=t.format,this.internalFormat=t.internalFormat,this.type=t.type,this.offset.copy(t.offset),this.repeat.copy(t.repeat),this.center.copy(t.center),this.rotation=t.rotation,this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrix.copy(t.matrix),this.generateMipmaps=t.generateMipmaps,this.premultiplyAlpha=t.premultiplyAlpha,this.flipY=t.flipY,this.unpackAlignment=t.unpackAlignment,this.colorSpace=t.colorSpace,this.userData=JSON.parse(JSON.stringify(t.userData)),this.needsUpdate=!0,this}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.textures[this.uuid]!==void 0)return t.textures[this.uuid];let i={metadata:{version:4.6,type:"Texture",generator:"Texture.toJSON"},uuid:this.uuid,name:this.name,image:this.source.toJSON(t).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(i.userData=this.userData),e||(t.textures[this.uuid]=i),i}dispose(){this.dispatchEvent({type:"dispose"})}transformUv(t){if(this.mapping!==sh)return t;if(t.applyMatrix3(this.matrix),t.x<0||t.x>1)switch(this.wrapS){case fa:t.x=t.x-Math.floor(t.x);break;case yn:t.x=t.x<0?0:1;break;case da:Math.abs(Math.floor(t.x)%2)===1?t.x=Math.ceil(t.x)-t.x:t.x=t.x-Math.floor(t.x);break}if(t.y<0||t.y>1)switch(this.wrapT){case fa:t.y=t.y-Math.floor(t.y);break;case yn:t.y=t.y<0?0:1;break;case da:Math.abs(Math.floor(t.y)%2)===1?t.y=Math.ceil(t.y)-t.y:t.y=t.y-Math.floor(t.y);break}return this.flipY&&(t.y=1-t.y),t}set needsUpdate(t){t===!0&&(this.version++,this.source.needsUpdate=!0)}get encoding(){return is("THREE.Texture: Property .encoding has been replaced by .colorSpace."),this.colorSpace===De?xi:fh}set encoding(t){is("THREE.Texture: Property .encoding has been replaced by .colorSpace."),this.colorSpace=t===xi?De:un}};fn.DEFAULT_IMAGE=null;fn.DEFAULT_MAPPING=sh;fn.DEFAULT_ANISOTROPY=1;var ke=class n{constructor(t=0,e=0,i=0,r=1){n.prototype.isVector4=!0,this.x=t,this.y=e,this.z=i,this.w=r}get width(){return this.z}set width(t){this.z=t}get height(){return this.w}set height(t){this.w=t}set(t,e,i,r){return this.x=t,this.y=e,this.z=i,this.w=r,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this.w=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setW(t){return this.w=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;case 3:this.w=e;break;default:throw new Error("index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw new Error("index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this.w=t.w!==void 0?t.w:1,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this.w+=t.w,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this.w+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this.w=t.w+e.w,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this.w+=t.w*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this.w-=t.w,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this.w-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this.w=t.w-e.w,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this.w*=t.w,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this.w*=t,this}applyMatrix4(t){let e=this.x,i=this.y,r=this.z,o=this.w,c=t.elements;return this.x=c[0]*e+c[4]*i+c[8]*r+c[12]*o,this.y=c[1]*e+c[5]*i+c[9]*r+c[13]*o,this.z=c[2]*e+c[6]*i+c[10]*r+c[14]*o,this.w=c[3]*e+c[7]*i+c[11]*r+c[15]*o,this}divideScalar(t){return this.multiplyScalar(1/t)}setAxisAngleFromQuaternion(t){this.w=2*Math.acos(t.w);let e=Math.sqrt(1-t.w*t.w);return e<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=t.x/e,this.y=t.y/e,this.z=t.z/e),this}setAxisAngleFromRotationMatrix(t){let e,i,r,o,u=t.elements,f=u[0],p=u[4],m=u[8],_=u[1],v=u[5],M=u[9],T=u[2],y=u[6],x=u[10];if(Math.abs(p-_)<.01&&Math.abs(m-T)<.01&&Math.abs(M-y)<.01){if(Math.abs(p+_)<.1&&Math.abs(m+T)<.1&&Math.abs(M+y)<.1&&Math.abs(f+v+x-3)<.1)return this.set(1,0,0,0),this;e=Math.PI;let S=(f+1)/2,I=(v+1)/2,H=(x+1)/2,F=(p+_)/4,B=(m+T)/4,et=(M+y)/4;return S>I&&S>H?S<.01?(i=0,r=.707106781,o=.707106781):(i=Math.sqrt(S),r=F/i,o=B/i):I>H?I<.01?(i=.707106781,r=0,o=.707106781):(r=Math.sqrt(I),i=F/r,o=et/r):H<.01?(i=.707106781,r=.707106781,o=0):(o=Math.sqrt(H),i=B/o,r=et/o),this.set(i,r,o,e),this}let L=Math.sqrt((y-M)*(y-M)+(m-T)*(m-T)+(_-p)*(_-p));return Math.abs(L)<.001&&(L=1),this.x=(y-M)/L,this.y=(m-T)/L,this.z=(_-p)/L,this.w=Math.acos((f+v+x-1)/2),this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this.w=Math.min(this.w,t.w),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this.w=Math.max(this.w,t.w),this}clamp(t,e){return this.x=Math.max(t.x,Math.min(e.x,this.x)),this.y=Math.max(t.y,Math.min(e.y,this.y)),this.z=Math.max(t.z,Math.min(e.z,this.z)),this.w=Math.max(t.w,Math.min(e.w,this.w)),this}clampScalar(t,e){return this.x=Math.max(t,Math.min(e,this.x)),this.y=Math.max(t,Math.min(e,this.y)),this.z=Math.max(t,Math.min(e,this.z)),this.w=Math.max(t,Math.min(e,this.w)),this}clampLength(t,e){let i=this.length();return this.divideScalar(i||1).multiplyScalar(Math.max(t,Math.min(e,i)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z+this.w*t.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this.w+=(t.w-this.w)*e,this}lerpVectors(t,e,i){return this.x=t.x+(e.x-t.x)*i,this.y=t.y+(e.y-t.y)*i,this.z=t.z+(e.z-t.z)*i,this.w=t.w+(e.w-t.w)*i,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z&&t.w===this.w}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this.w=t[e+3],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t[e+3]=this.w,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this.w=t.getW(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}},ga=class extends wn{constructor(t=1,e=1,i={}){super(),this.isRenderTarget=!0,this.width=t,this.height=e,this.depth=1,this.scissor=new ke(0,0,t,e),this.scissorTest=!1,this.viewport=new ke(0,0,t,e);let r={width:t,height:e,depth:1};i.encoding!==void 0&&(is("THREE.WebGLRenderTarget: option.encoding has been replaced by option.colorSpace."),i.colorSpace=i.encoding===xi?De:un),i=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:en,depthBuffer:!0,stencilBuffer:!1,depthTexture:null,samples:0},i),this.texture=new fn(r,i.mapping,i.wrapS,i.wrapT,i.magFilter,i.minFilter,i.format,i.type,i.anisotropy,i.colorSpace),this.texture.isRenderTargetTexture=!0,this.texture.flipY=!1,this.texture.generateMipmaps=i.generateMipmaps,this.texture.internalFormat=i.internalFormat,this.depthBuffer=i.depthBuffer,this.stencilBuffer=i.stencilBuffer,this.depthTexture=i.depthTexture,this.samples=i.samples}setSize(t,e,i=1){(this.width!==t||this.height!==e||this.depth!==i)&&(this.width=t,this.height=e,this.depth=i,this.texture.image.width=t,this.texture.image.height=e,this.texture.image.depth=i,this.dispose()),this.viewport.set(0,0,t,e),this.scissor.set(0,0,t,e)}clone(){return new this.constructor().copy(this)}copy(t){this.width=t.width,this.height=t.height,this.depth=t.depth,this.scissor.copy(t.scissor),this.scissorTest=t.scissorTest,this.viewport.copy(t.viewport),this.texture=t.texture.clone(),this.texture.isRenderTargetTexture=!0;let e=Object.assign({},t.texture.image);return this.texture.source=new Gr(e),this.depthBuffer=t.depthBuffer,this.stencilBuffer=t.stencilBuffer,t.depthTexture!==null&&(this.depthTexture=t.depthTexture.clone()),this.samples=t.samples,this}dispose(){this.dispatchEvent({type:"dispose"})}},Gn=class extends ga{constructor(t=1,e=1,i={}){super(t,e,i),this.isWebGLRenderTarget=!0}},Xr=class extends fn{constructor(t=null,e=1,i=1,r=1){super(null),this.isDataArrayTexture=!0,this.image={data:t,width:e,height:i,depth:r},this.magFilter=Ke,this.minFilter=Ke,this.wrapR=yn,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}};var _a=class extends fn{constructor(t=null,e=1,i=1,r=1){super(null),this.isData3DTexture=!0,this.image={data:t,width:e,height:i,depth:r},this.magFilter=Ke,this.minFilter=Ke,this.wrapR=yn,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}};var Mn=class{constructor(t=0,e=0,i=0,r=1){this.isQuaternion=!0,this._x=t,this._y=e,this._z=i,this._w=r}static slerpFlat(t,e,i,r,o,c,l){let u=i[r+0],f=i[r+1],p=i[r+2],m=i[r+3],_=o[c+0],v=o[c+1],M=o[c+2],T=o[c+3];if(l===0){t[e+0]=u,t[e+1]=f,t[e+2]=p,t[e+3]=m;return}if(l===1){t[e+0]=_,t[e+1]=v,t[e+2]=M,t[e+3]=T;return}if(m!==T||u!==_||f!==v||p!==M){let y=1-l,x=u*_+f*v+p*M+m*T,L=x>=0?1:-1,S=1-x*x;if(S>Number.EPSILON){let H=Math.sqrt(S),F=Math.atan2(H,x*L);y=Math.sin(y*F)/H,l=Math.sin(l*F)/H}let I=l*L;if(u=u*y+_*I,f=f*y+v*I,p=p*y+M*I,m=m*y+T*I,y===1-l){let H=1/Math.sqrt(u*u+f*f+p*p+m*m);u*=H,f*=H,p*=H,m*=H}}t[e]=u,t[e+1]=f,t[e+2]=p,t[e+3]=m}static multiplyQuaternionsFlat(t,e,i,r,o,c){let l=i[r],u=i[r+1],f=i[r+2],p=i[r+3],m=o[c],_=o[c+1],v=o[c+2],M=o[c+3];return t[e]=l*M+p*m+u*v-f*_,t[e+1]=u*M+p*_+f*m-l*v,t[e+2]=f*M+p*v+l*_-u*m,t[e+3]=p*M-l*m-u*_-f*v,t}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get w(){return this._w}set w(t){this._w=t,this._onChangeCallback()}set(t,e,i,r){return this._x=t,this._y=e,this._z=i,this._w=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(t){return this._x=t.x,this._y=t.y,this._z=t.z,this._w=t.w,this._onChangeCallback(),this}setFromEuler(t,e=!0){let i=t._x,r=t._y,o=t._z,c=t._order,l=Math.cos,u=Math.sin,f=l(i/2),p=l(r/2),m=l(o/2),_=u(i/2),v=u(r/2),M=u(o/2);switch(c){case"XYZ":this._x=_*p*m+f*v*M,this._y=f*v*m-_*p*M,this._z=f*p*M+_*v*m,this._w=f*p*m-_*v*M;break;case"YXZ":this._x=_*p*m+f*v*M,this._y=f*v*m-_*p*M,this._z=f*p*M-_*v*m,this._w=f*p*m+_*v*M;break;case"ZXY":this._x=_*p*m-f*v*M,this._y=f*v*m+_*p*M,this._z=f*p*M+_*v*m,this._w=f*p*m-_*v*M;break;case"ZYX":this._x=_*p*m-f*v*M,this._y=f*v*m+_*p*M,this._z=f*p*M-_*v*m,this._w=f*p*m+_*v*M;break;case"YZX":this._x=_*p*m+f*v*M,this._y=f*v*m+_*p*M,this._z=f*p*M-_*v*m,this._w=f*p*m-_*v*M;break;case"XZY":this._x=_*p*m-f*v*M,this._y=f*v*m-_*p*M,this._z=f*p*M+_*v*m,this._w=f*p*m+_*v*M;break;default:console.warn("THREE.Quaternion: .setFromEuler() encountered an unknown order: "+c)}return e===!0&&this._onChangeCallback(),this}setFromAxisAngle(t,e){let i=e/2,r=Math.sin(i);return this._x=t.x*r,this._y=t.y*r,this._z=t.z*r,this._w=Math.cos(i),this._onChangeCallback(),this}setFromRotationMatrix(t){let e=t.elements,i=e[0],r=e[4],o=e[8],c=e[1],l=e[5],u=e[9],f=e[2],p=e[6],m=e[10],_=i+l+m;if(_>0){let v=.5/Math.sqrt(_+1);this._w=.25/v,this._x=(p-u)*v,this._y=(o-f)*v,this._z=(c-r)*v}else if(i>l&&i>m){let v=2*Math.sqrt(1+i-l-m);this._w=(p-u)/v,this._x=.25*v,this._y=(r+c)/v,this._z=(o+f)/v}else if(l>m){let v=2*Math.sqrt(1+l-i-m);this._w=(o-f)/v,this._x=(r+c)/v,this._y=.25*v,this._z=(u+p)/v}else{let v=2*Math.sqrt(1+m-i-l);this._w=(c-r)/v,this._x=(o+f)/v,this._y=(u+p)/v,this._z=.25*v}return this._onChangeCallback(),this}setFromUnitVectors(t,e){let i=t.dot(e)+1;return i<Number.EPSILON?(i=0,Math.abs(t.x)>Math.abs(t.z)?(this._x=-t.y,this._y=t.x,this._z=0,this._w=i):(this._x=0,this._y=-t.z,this._z=t.y,this._w=i)):(this._x=t.y*e.z-t.z*e.y,this._y=t.z*e.x-t.x*e.z,this._z=t.x*e.y-t.y*e.x,this._w=i),this.normalize()}angleTo(t){return 2*Math.acos(Math.abs(ze(this.dot(t),-1,1)))}rotateTowards(t,e){let i=this.angleTo(t);if(i===0)return this;let r=Math.min(1,e/i);return this.slerp(t,r),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(t){return this._x*t._x+this._y*t._y+this._z*t._z+this._w*t._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let t=this.length();return t===0?(this._x=0,this._y=0,this._z=0,this._w=1):(t=1/t,this._x=this._x*t,this._y=this._y*t,this._z=this._z*t,this._w=this._w*t),this._onChangeCallback(),this}multiply(t){return this.multiplyQuaternions(this,t)}premultiply(t){return this.multiplyQuaternions(t,this)}multiplyQuaternions(t,e){let i=t._x,r=t._y,o=t._z,c=t._w,l=e._x,u=e._y,f=e._z,p=e._w;return this._x=i*p+c*l+r*f-o*u,this._y=r*p+c*u+o*l-i*f,this._z=o*p+c*f+i*u-r*l,this._w=c*p-i*l-r*u-o*f,this._onChangeCallback(),this}slerp(t,e){if(e===0)return this;if(e===1)return this.copy(t);let i=this._x,r=this._y,o=this._z,c=this._w,l=c*t._w+i*t._x+r*t._y+o*t._z;if(l<0?(this._w=-t._w,this._x=-t._x,this._y=-t._y,this._z=-t._z,l=-l):this.copy(t),l>=1)return this._w=c,this._x=i,this._y=r,this._z=o,this;let u=1-l*l;if(u<=Number.EPSILON){let v=1-e;return this._w=v*c+e*this._w,this._x=v*i+e*this._x,this._y=v*r+e*this._y,this._z=v*o+e*this._z,this.normalize(),this}let f=Math.sqrt(u),p=Math.atan2(f,l),m=Math.sin((1-e)*p)/f,_=Math.sin(e*p)/f;return this._w=c*m+this._w*_,this._x=i*m+this._x*_,this._y=r*m+this._y*_,this._z=o*m+this._z*_,this._onChangeCallback(),this}slerpQuaternions(t,e,i){return this.copy(t).slerp(e,i)}random(){let t=Math.random(),e=Math.sqrt(1-t),i=Math.sqrt(t),r=2*Math.PI*Math.random(),o=2*Math.PI*Math.random();return this.set(e*Math.cos(r),i*Math.sin(o),i*Math.cos(o),e*Math.sin(r))}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._w===this._w}fromArray(t,e=0){return this._x=t[e],this._y=t[e+1],this._z=t[e+2],this._w=t[e+3],this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._w,t}fromBufferAttribute(t,e){return this._x=t.getX(e),this._y=t.getY(e),this._z=t.getZ(e),this._w=t.getW(e),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}},Y=class n{constructor(t=0,e=0,i=0){n.prototype.isVector3=!0,this.x=t,this.y=e,this.z=i}set(t,e,i){return i===void 0&&(i=this.z),this.x=t,this.y=e,this.z=i,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;default:throw new Error("index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw new Error("index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this}multiplyVectors(t,e){return this.x=t.x*e.x,this.y=t.y*e.y,this.z=t.z*e.z,this}applyEuler(t){return this.applyQuaternion(lc.setFromEuler(t))}applyAxisAngle(t,e){return this.applyQuaternion(lc.setFromAxisAngle(t,e))}applyMatrix3(t){let e=this.x,i=this.y,r=this.z,o=t.elements;return this.x=o[0]*e+o[3]*i+o[6]*r,this.y=o[1]*e+o[4]*i+o[7]*r,this.z=o[2]*e+o[5]*i+o[8]*r,this}applyNormalMatrix(t){return this.applyMatrix3(t).normalize()}applyMatrix4(t){let e=this.x,i=this.y,r=this.z,o=t.elements,c=1/(o[3]*e+o[7]*i+o[11]*r+o[15]);return this.x=(o[0]*e+o[4]*i+o[8]*r+o[12])*c,this.y=(o[1]*e+o[5]*i+o[9]*r+o[13])*c,this.z=(o[2]*e+o[6]*i+o[10]*r+o[14])*c,this}applyQuaternion(t){let e=this.x,i=this.y,r=this.z,o=t.x,c=t.y,l=t.z,u=t.w,f=2*(c*r-l*i),p=2*(l*e-o*r),m=2*(o*i-c*e);return this.x=e+u*f+c*m-l*p,this.y=i+u*p+l*f-o*m,this.z=r+u*m+o*p-c*f,this}project(t){return this.applyMatrix4(t.matrixWorldInverse).applyMatrix4(t.projectionMatrix)}unproject(t){return this.applyMatrix4(t.projectionMatrixInverse).applyMatrix4(t.matrixWorld)}transformDirection(t){let e=this.x,i=this.y,r=this.z,o=t.elements;return this.x=o[0]*e+o[4]*i+o[8]*r,this.y=o[1]*e+o[5]*i+o[9]*r,this.z=o[2]*e+o[6]*i+o[10]*r,this.normalize()}divide(t){return this.x/=t.x,this.y/=t.y,this.z/=t.z,this}divideScalar(t){return this.multiplyScalar(1/t)}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this}clamp(t,e){return this.x=Math.max(t.x,Math.min(e.x,this.x)),this.y=Math.max(t.y,Math.min(e.y,this.y)),this.z=Math.max(t.z,Math.min(e.z,this.z)),this}clampScalar(t,e){return this.x=Math.max(t,Math.min(e,this.x)),this.y=Math.max(t,Math.min(e,this.y)),this.z=Math.max(t,Math.min(e,this.z)),this}clampLength(t,e){let i=this.length();return this.divideScalar(i||1).multiplyScalar(Math.max(t,Math.min(e,i)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this}lerpVectors(t,e,i){return this.x=t.x+(e.x-t.x)*i,this.y=t.y+(e.y-t.y)*i,this.z=t.z+(e.z-t.z)*i,this}cross(t){return this.crossVectors(this,t)}crossVectors(t,e){let i=t.x,r=t.y,o=t.z,c=e.x,l=e.y,u=e.z;return this.x=r*u-o*l,this.y=o*c-i*u,this.z=i*l-r*c,this}projectOnVector(t){let e=t.lengthSq();if(e===0)return this.set(0,0,0);let i=t.dot(this)/e;return this.copy(t).multiplyScalar(i)}projectOnPlane(t){return Fo.copy(this).projectOnVector(t),this.sub(Fo)}reflect(t){return this.sub(Fo.copy(t).multiplyScalar(2*this.dot(t)))}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let i=this.dot(t)/e;return Math.acos(ze(i,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,i=this.y-t.y,r=this.z-t.z;return e*e+i*i+r*r}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)+Math.abs(this.z-t.z)}setFromSpherical(t){return this.setFromSphericalCoords(t.radius,t.phi,t.theta)}setFromSphericalCoords(t,e,i){let r=Math.sin(e)*t;return this.x=r*Math.sin(i),this.y=Math.cos(e)*t,this.z=r*Math.cos(i),this}setFromCylindrical(t){return this.setFromCylindricalCoords(t.radius,t.theta,t.y)}setFromCylindricalCoords(t,e,i){return this.x=t*Math.sin(e),this.y=i,this.z=t*Math.cos(e),this}setFromMatrixPosition(t){let e=t.elements;return this.x=e[12],this.y=e[13],this.z=e[14],this}setFromMatrixScale(t){let e=this.setFromMatrixColumn(t,0).length(),i=this.setFromMatrixColumn(t,1).length(),r=this.setFromMatrixColumn(t,2).length();return this.x=e,this.y=i,this.z=r,this}setFromMatrixColumn(t,e){return this.fromArray(t.elements,e*4)}setFromMatrix3Column(t,e){return this.fromArray(t.elements,e*3)}setFromEuler(t){return this.x=t._x,this.y=t._y,this.z=t._z,this}setFromColor(t){return this.x=t.r,this.y=t.g,this.z=t.b,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){let t=(Math.random()-.5)*2,e=Math.random()*Math.PI*2,i=Math.sqrt(1-t**2);return this.x=i*Math.cos(e),this.y=i*Math.sin(e),this.z=t,this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}},Fo=new Y,lc=new Mn,sn=class{constructor(t=new Y(1/0,1/0,1/0),e=new Y(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=t,this.max=e}set(t,e){return this.min.copy(t),this.max.copy(e),this}setFromArray(t){this.makeEmpty();for(let e=0,i=t.length;e<i;e+=3)this.expandByPoint(mn.fromArray(t,e));return this}setFromBufferAttribute(t){this.makeEmpty();for(let e=0,i=t.count;e<i;e++)this.expandByPoint(mn.fromBufferAttribute(t,e));return this}setFromPoints(t){this.makeEmpty();for(let e=0,i=t.length;e<i;e++)this.expandByPoint(t[e]);return this}setFromCenterAndSize(t,e){let i=mn.copy(e).multiplyScalar(.5);return this.min.copy(t).sub(i),this.max.copy(t).add(i),this}setFromObject(t,e=!1){return this.makeEmpty(),this.expandByObject(t,e)}clone(){return new this.constructor().copy(this)}copy(t){return this.min.copy(t.min),this.max.copy(t.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(t){return this.isEmpty()?t.set(0,0,0):t.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(t){return this.isEmpty()?t.set(0,0,0):t.subVectors(this.max,this.min)}expandByPoint(t){return this.min.min(t),this.max.max(t),this}expandByVector(t){return this.min.sub(t),this.max.add(t),this}expandByScalar(t){return this.min.addScalar(-t),this.max.addScalar(t),this}expandByObject(t,e=!1){t.updateWorldMatrix(!1,!1);let i=t.geometry;if(i!==void 0){let o=i.getAttribute("position");if(e===!0&&o!==void 0&&t.isInstancedMesh!==!0)for(let c=0,l=o.count;c<l;c++)t.isMesh===!0?t.getVertexPosition(c,mn):mn.fromBufferAttribute(o,c),mn.applyMatrix4(t.matrixWorld),this.expandByPoint(mn);else t.boundingBox!==void 0?(t.boundingBox===null&&t.computeBoundingBox(),rr.copy(t.boundingBox)):(i.boundingBox===null&&i.computeBoundingBox(),rr.copy(i.boundingBox)),rr.applyMatrix4(t.matrixWorld),this.union(rr)}let r=t.children;for(let o=0,c=r.length;o<c;o++)this.expandByObject(r[o],e);return this}containsPoint(t){return!(t.x<this.min.x||t.x>this.max.x||t.y<this.min.y||t.y>this.max.y||t.z<this.min.z||t.z>this.max.z)}containsBox(t){return this.min.x<=t.min.x&&t.max.x<=this.max.x&&this.min.y<=t.min.y&&t.max.y<=this.max.y&&this.min.z<=t.min.z&&t.max.z<=this.max.z}getParameter(t,e){return e.set((t.x-this.min.x)/(this.max.x-this.min.x),(t.y-this.min.y)/(this.max.y-this.min.y),(t.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(t){return!(t.max.x<this.min.x||t.min.x>this.max.x||t.max.y<this.min.y||t.min.y>this.max.y||t.max.z<this.min.z||t.min.z>this.max.z)}intersectsSphere(t){return this.clampPoint(t.center,mn),mn.distanceToSquared(t.center)<=t.radius*t.radius}intersectsPlane(t){let e,i;return t.normal.x>0?(e=t.normal.x*this.min.x,i=t.normal.x*this.max.x):(e=t.normal.x*this.max.x,i=t.normal.x*this.min.x),t.normal.y>0?(e+=t.normal.y*this.min.y,i+=t.normal.y*this.max.y):(e+=t.normal.y*this.max.y,i+=t.normal.y*this.min.y),t.normal.z>0?(e+=t.normal.z*this.min.z,i+=t.normal.z*this.max.z):(e+=t.normal.z*this.max.z,i+=t.normal.z*this.min.z),e<=-t.constant&&i>=-t.constant}intersectsTriangle(t){if(this.isEmpty())return!1;this.getCenter(ws),or.subVectors(this.max,ws),Fi.subVectors(t.a,ws),Bi.subVectors(t.b,ws),zi.subVectors(t.c,ws),Wn.subVectors(Bi,Fi),Yn.subVectors(zi,Bi),li.subVectors(Fi,zi);let e=[0,-Wn.z,Wn.y,0,-Yn.z,Yn.y,0,-li.z,li.y,Wn.z,0,-Wn.x,Yn.z,0,-Yn.x,li.z,0,-li.x,-Wn.y,Wn.x,0,-Yn.y,Yn.x,0,-li.y,li.x,0];return!Bo(e,Fi,Bi,zi,or)||(e=[1,0,0,0,1,0,0,0,1],!Bo(e,Fi,Bi,zi,or))?!1:(ar.crossVectors(Wn,Yn),e=[ar.x,ar.y,ar.z],Bo(e,Fi,Bi,zi,or))}clampPoint(t,e){return e.copy(t).clamp(this.min,this.max)}distanceToPoint(t){return this.clampPoint(t,mn).distanceTo(t)}getBoundingSphere(t){return this.isEmpty()?t.makeEmpty():(this.getCenter(t.center),t.radius=this.getSize(mn).length()*.5),t}intersect(t){return this.min.max(t.min),this.max.min(t.max),this.isEmpty()&&this.makeEmpty(),this}union(t){return this.min.min(t.min),this.max.max(t.max),this}applyMatrix4(t){return this.isEmpty()?this:(Dn[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(t),Dn[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(t),Dn[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(t),Dn[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(t),Dn[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(t),Dn[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(t),Dn[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(t),Dn[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(t),this.setFromPoints(Dn),this)}translate(t){return this.min.add(t),this.max.add(t),this}equals(t){return t.min.equals(this.min)&&t.max.equals(this.max)}},Dn=[new Y,new Y,new Y,new Y,new Y,new Y,new Y,new Y],mn=new Y,rr=new sn,Fi=new Y,Bi=new Y,zi=new Y,Wn=new Y,Yn=new Y,li=new Y,ws=new Y,or=new Y,ar=new Y,ci=new Y;function Bo(n,t,e,i,r){for(let o=0,c=n.length-3;o<=c;o+=3){ci.fromArray(n,o);let l=r.x*Math.abs(ci.x)+r.y*Math.abs(ci.y)+r.z*Math.abs(ci.z),u=t.dot(ci),f=e.dot(ci),p=i.dot(ci);if(Math.max(-Math.max(u,f,p),Math.min(u,f,p))>l)return!1}return!0}var Rf=new sn,As=new Y,zo=new Y,ni=class{constructor(t=new Y,e=-1){this.isSphere=!0,this.center=t,this.radius=e}set(t,e){return this.center.copy(t),this.radius=e,this}setFromPoints(t,e){let i=this.center;e!==void 0?i.copy(e):Rf.setFromPoints(t).getCenter(i);let r=0;for(let o=0,c=t.length;o<c;o++)r=Math.max(r,i.distanceToSquared(t[o]));return this.radius=Math.sqrt(r),this}copy(t){return this.center.copy(t.center),this.radius=t.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(t){return t.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(t){return t.distanceTo(this.center)-this.radius}intersectsSphere(t){let e=this.radius+t.radius;return t.center.distanceToSquared(this.center)<=e*e}intersectsBox(t){return t.intersectsSphere(this)}intersectsPlane(t){return Math.abs(t.distanceToPoint(this.center))<=this.radius}clampPoint(t,e){let i=this.center.distanceToSquared(t);return e.copy(t),i>this.radius*this.radius&&(e.sub(this.center).normalize(),e.multiplyScalar(this.radius).add(this.center)),e}getBoundingBox(t){return this.isEmpty()?(t.makeEmpty(),t):(t.set(this.center,this.center),t.expandByScalar(this.radius),t)}applyMatrix4(t){return this.center.applyMatrix4(t),this.radius=this.radius*t.getMaxScaleOnAxis(),this}translate(t){return this.center.add(t),this}expandByPoint(t){if(this.isEmpty())return this.center.copy(t),this.radius=0,this;As.subVectors(t,this.center);let e=As.lengthSq();if(e>this.radius*this.radius){let i=Math.sqrt(e),r=(i-this.radius)*.5;this.center.addScaledVector(As,r/i),this.radius+=r}return this}union(t){return t.isEmpty()?this:this.isEmpty()?(this.copy(t),this):(this.center.equals(t.center)===!0?this.radius=Math.max(this.radius,t.radius):(zo.subVectors(t.center,this.center).setLength(t.radius),this.expandByPoint(As.copy(t.center).add(zo)),this.expandByPoint(As.copy(t.center).sub(zo))),this)}equals(t){return t.center.equals(this.center)&&t.radius===this.radius}clone(){return new this.constructor().copy(this)}},Nn=new Y,ko=new Y,lr=new Y,qn=new Y,Vo=new Y,cr=new Y,Ho=new Y,vi=class{constructor(t=new Y,e=new Y(0,0,-1)){this.origin=t,this.direction=e}set(t,e){return this.origin.copy(t),this.direction.copy(e),this}copy(t){return this.origin.copy(t.origin),this.direction.copy(t.direction),this}at(t,e){return e.copy(this.origin).addScaledVector(this.direction,t)}lookAt(t){return this.direction.copy(t).sub(this.origin).normalize(),this}recast(t){return this.origin.copy(this.at(t,Nn)),this}closestPointToPoint(t,e){e.subVectors(t,this.origin);let i=e.dot(this.direction);return i<0?e.copy(this.origin):e.copy(this.origin).addScaledVector(this.direction,i)}distanceToPoint(t){return Math.sqrt(this.distanceSqToPoint(t))}distanceSqToPoint(t){let e=Nn.subVectors(t,this.origin).dot(this.direction);return e<0?this.origin.distanceToSquared(t):(Nn.copy(this.origin).addScaledVector(this.direction,e),Nn.distanceToSquared(t))}distanceSqToSegment(t,e,i,r){ko.copy(t).add(e).multiplyScalar(.5),lr.copy(e).sub(t).normalize(),qn.copy(this.origin).sub(ko);let o=t.distanceTo(e)*.5,c=-this.direction.dot(lr),l=qn.dot(this.direction),u=-qn.dot(lr),f=qn.lengthSq(),p=Math.abs(1-c*c),m,_,v,M;if(p>0)if(m=c*u-l,_=c*l-u,M=o*p,m>=0)if(_>=-M)if(_<=M){let T=1/p;m*=T,_*=T,v=m*(m+c*_+2*l)+_*(c*m+_+2*u)+f}else _=o,m=Math.max(0,-(c*_+l)),v=-m*m+_*(_+2*u)+f;else _=-o,m=Math.max(0,-(c*_+l)),v=-m*m+_*(_+2*u)+f;else _<=-M?(m=Math.max(0,-(-c*o+l)),_=m>0?-o:Math.min(Math.max(-o,-u),o),v=-m*m+_*(_+2*u)+f):_<=M?(m=0,_=Math.min(Math.max(-o,-u),o),v=_*(_+2*u)+f):(m=Math.max(0,-(c*o+l)),_=m>0?o:Math.min(Math.max(-o,-u),o),v=-m*m+_*(_+2*u)+f);else _=c>0?-o:o,m=Math.max(0,-(c*_+l)),v=-m*m+_*(_+2*u)+f;return i&&i.copy(this.origin).addScaledVector(this.direction,m),r&&r.copy(ko).addScaledVector(lr,_),v}intersectSphere(t,e){Nn.subVectors(t.center,this.origin);let i=Nn.dot(this.direction),r=Nn.dot(Nn)-i*i,o=t.radius*t.radius;if(r>o)return null;let c=Math.sqrt(o-r),l=i-c,u=i+c;return u<0?null:l<0?this.at(u,e):this.at(l,e)}intersectsSphere(t){return this.distanceSqToPoint(t.center)<=t.radius*t.radius}distanceToPlane(t){let e=t.normal.dot(this.direction);if(e===0)return t.distanceToPoint(this.origin)===0?0:null;let i=-(this.origin.dot(t.normal)+t.constant)/e;return i>=0?i:null}intersectPlane(t,e){let i=this.distanceToPlane(t);return i===null?null:this.at(i,e)}intersectsPlane(t){let e=t.distanceToPoint(this.origin);return e===0||t.normal.dot(this.direction)*e<0}intersectBox(t,e){let i,r,o,c,l,u,f=1/this.direction.x,p=1/this.direction.y,m=1/this.direction.z,_=this.origin;return f>=0?(i=(t.min.x-_.x)*f,r=(t.max.x-_.x)*f):(i=(t.max.x-_.x)*f,r=(t.min.x-_.x)*f),p>=0?(o=(t.min.y-_.y)*p,c=(t.max.y-_.y)*p):(o=(t.max.y-_.y)*p,c=(t.min.y-_.y)*p),i>c||o>r||((o>i||isNaN(i))&&(i=o),(c<r||isNaN(r))&&(r=c),m>=0?(l=(t.min.z-_.z)*m,u=(t.max.z-_.z)*m):(l=(t.max.z-_.z)*m,u=(t.min.z-_.z)*m),i>u||l>r)||((l>i||i!==i)&&(i=l),(u<r||r!==r)&&(r=u),r<0)?null:this.at(i>=0?i:r,e)}intersectsBox(t){return this.intersectBox(t,Nn)!==null}intersectTriangle(t,e,i,r,o){Vo.subVectors(e,t),cr.subVectors(i,t),Ho.crossVectors(Vo,cr);let c=this.direction.dot(Ho),l;if(c>0){if(r)return null;l=1}else if(c<0)l=-1,c=-c;else return null;qn.subVectors(this.origin,t);let u=l*this.direction.dot(cr.crossVectors(qn,cr));if(u<0)return null;let f=l*this.direction.dot(Vo.cross(qn));if(f<0||u+f>c)return null;let p=-l*qn.dot(Ho);return p<0?null:this.at(p/c,o)}applyMatrix4(t){return this.origin.applyMatrix4(t),this.direction.transformDirection(t),this}equals(t){return t.origin.equals(this.origin)&&t.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}},ve=class n{constructor(t,e,i,r,o,c,l,u,f,p,m,_,v,M,T,y){n.prototype.isMatrix4=!0,this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],t!==void 0&&this.set(t,e,i,r,o,c,l,u,f,p,m,_,v,M,T,y)}set(t,e,i,r,o,c,l,u,f,p,m,_,v,M,T,y){let x=this.elements;return x[0]=t,x[4]=e,x[8]=i,x[12]=r,x[1]=o,x[5]=c,x[9]=l,x[13]=u,x[2]=f,x[6]=p,x[10]=m,x[14]=_,x[3]=v,x[7]=M,x[11]=T,x[15]=y,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new n().fromArray(this.elements)}copy(t){let e=this.elements,i=t.elements;return e[0]=i[0],e[1]=i[1],e[2]=i[2],e[3]=i[3],e[4]=i[4],e[5]=i[5],e[6]=i[6],e[7]=i[7],e[8]=i[8],e[9]=i[9],e[10]=i[10],e[11]=i[11],e[12]=i[12],e[13]=i[13],e[14]=i[14],e[15]=i[15],this}copyPosition(t){let e=this.elements,i=t.elements;return e[12]=i[12],e[13]=i[13],e[14]=i[14],this}setFromMatrix3(t){let e=t.elements;return this.set(e[0],e[3],e[6],0,e[1],e[4],e[7],0,e[2],e[5],e[8],0,0,0,0,1),this}extractBasis(t,e,i){return t.setFromMatrixColumn(this,0),e.setFromMatrixColumn(this,1),i.setFromMatrixColumn(this,2),this}makeBasis(t,e,i){return this.set(t.x,e.x,i.x,0,t.y,e.y,i.y,0,t.z,e.z,i.z,0,0,0,0,1),this}extractRotation(t){let e=this.elements,i=t.elements,r=1/ki.setFromMatrixColumn(t,0).length(),o=1/ki.setFromMatrixColumn(t,1).length(),c=1/ki.setFromMatrixColumn(t,2).length();return e[0]=i[0]*r,e[1]=i[1]*r,e[2]=i[2]*r,e[3]=0,e[4]=i[4]*o,e[5]=i[5]*o,e[6]=i[6]*o,e[7]=0,e[8]=i[8]*c,e[9]=i[9]*c,e[10]=i[10]*c,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromEuler(t){let e=this.elements,i=t.x,r=t.y,o=t.z,c=Math.cos(i),l=Math.sin(i),u=Math.cos(r),f=Math.sin(r),p=Math.cos(o),m=Math.sin(o);if(t.order==="XYZ"){let _=c*p,v=c*m,M=l*p,T=l*m;e[0]=u*p,e[4]=-u*m,e[8]=f,e[1]=v+M*f,e[5]=_-T*f,e[9]=-l*u,e[2]=T-_*f,e[6]=M+v*f,e[10]=c*u}else if(t.order==="YXZ"){let _=u*p,v=u*m,M=f*p,T=f*m;e[0]=_+T*l,e[4]=M*l-v,e[8]=c*f,e[1]=c*m,e[5]=c*p,e[9]=-l,e[2]=v*l-M,e[6]=T+_*l,e[10]=c*u}else if(t.order==="ZXY"){let _=u*p,v=u*m,M=f*p,T=f*m;e[0]=_-T*l,e[4]=-c*m,e[8]=M+v*l,e[1]=v+M*l,e[5]=c*p,e[9]=T-_*l,e[2]=-c*f,e[6]=l,e[10]=c*u}else if(t.order==="ZYX"){let _=c*p,v=c*m,M=l*p,T=l*m;e[0]=u*p,e[4]=M*f-v,e[8]=_*f+T,e[1]=u*m,e[5]=T*f+_,e[9]=v*f-M,e[2]=-f,e[6]=l*u,e[10]=c*u}else if(t.order==="YZX"){let _=c*u,v=c*f,M=l*u,T=l*f;e[0]=u*p,e[4]=T-_*m,e[8]=M*m+v,e[1]=m,e[5]=c*p,e[9]=-l*p,e[2]=-f*p,e[6]=v*m+M,e[10]=_-T*m}else if(t.order==="XZY"){let _=c*u,v=c*f,M=l*u,T=l*f;e[0]=u*p,e[4]=-m,e[8]=f*p,e[1]=_*m+T,e[5]=c*p,e[9]=v*m-M,e[2]=M*m-v,e[6]=l*p,e[10]=T*m+_}return e[3]=0,e[7]=0,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromQuaternion(t){return this.compose(Lf,t,Df)}lookAt(t,e,i){let r=this.elements;return rn.subVectors(t,e),rn.lengthSq()===0&&(rn.z=1),rn.normalize(),Zn.crossVectors(i,rn),Zn.lengthSq()===0&&(Math.abs(i.z)===1?rn.x+=1e-4:rn.z+=1e-4,rn.normalize(),Zn.crossVectors(i,rn)),Zn.normalize(),hr.crossVectors(rn,Zn),r[0]=Zn.x,r[4]=hr.x,r[8]=rn.x,r[1]=Zn.y,r[5]=hr.y,r[9]=rn.y,r[2]=Zn.z,r[6]=hr.z,r[10]=rn.z,this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let i=t.elements,r=e.elements,o=this.elements,c=i[0],l=i[4],u=i[8],f=i[12],p=i[1],m=i[5],_=i[9],v=i[13],M=i[2],T=i[6],y=i[10],x=i[14],L=i[3],S=i[7],I=i[11],H=i[15],F=r[0],B=r[4],et=r[8],ft=r[12],E=r[1],w=r[5],J=r[9],j=r[13],U=r[2],O=r[6],q=r[10],N=r[14],P=r[3],W=r[7],Z=r[11],K=r[15];return o[0]=c*F+l*E+u*U+f*P,o[4]=c*B+l*w+u*O+f*W,o[8]=c*et+l*J+u*q+f*Z,o[12]=c*ft+l*j+u*N+f*K,o[1]=p*F+m*E+_*U+v*P,o[5]=p*B+m*w+_*O+v*W,o[9]=p*et+m*J+_*q+v*Z,o[13]=p*ft+m*j+_*N+v*K,o[2]=M*F+T*E+y*U+x*P,o[6]=M*B+T*w+y*O+x*W,o[10]=M*et+T*J+y*q+x*Z,o[14]=M*ft+T*j+y*N+x*K,o[3]=L*F+S*E+I*U+H*P,o[7]=L*B+S*w+I*O+H*W,o[11]=L*et+S*J+I*q+H*Z,o[15]=L*ft+S*j+I*N+H*K,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[4]*=t,e[8]*=t,e[12]*=t,e[1]*=t,e[5]*=t,e[9]*=t,e[13]*=t,e[2]*=t,e[6]*=t,e[10]*=t,e[14]*=t,e[3]*=t,e[7]*=t,e[11]*=t,e[15]*=t,this}determinant(){let t=this.elements,e=t[0],i=t[4],r=t[8],o=t[12],c=t[1],l=t[5],u=t[9],f=t[13],p=t[2],m=t[6],_=t[10],v=t[14],M=t[3],T=t[7],y=t[11],x=t[15];return M*(+o*u*m-r*f*m-o*l*_+i*f*_+r*l*v-i*u*v)+T*(+e*u*v-e*f*_+o*c*_-r*c*v+r*f*p-o*u*p)+y*(+e*f*m-e*l*v-o*c*m+i*c*v+o*l*p-i*f*p)+x*(-r*l*p-e*u*m+e*l*_+r*c*m-i*c*_+i*u*p)}transpose(){let t=this.elements,e;return e=t[1],t[1]=t[4],t[4]=e,e=t[2],t[2]=t[8],t[8]=e,e=t[6],t[6]=t[9],t[9]=e,e=t[3],t[3]=t[12],t[12]=e,e=t[7],t[7]=t[13],t[13]=e,e=t[11],t[11]=t[14],t[14]=e,this}setPosition(t,e,i){let r=this.elements;return t.isVector3?(r[12]=t.x,r[13]=t.y,r[14]=t.z):(r[12]=t,r[13]=e,r[14]=i),this}invert(){let t=this.elements,e=t[0],i=t[1],r=t[2],o=t[3],c=t[4],l=t[5],u=t[6],f=t[7],p=t[8],m=t[9],_=t[10],v=t[11],M=t[12],T=t[13],y=t[14],x=t[15],L=m*y*f-T*_*f+T*u*v-l*y*v-m*u*x+l*_*x,S=M*_*f-p*y*f-M*u*v+c*y*v+p*u*x-c*_*x,I=p*T*f-M*m*f+M*l*v-c*T*v-p*l*x+c*m*x,H=M*m*u-p*T*u-M*l*_+c*T*_+p*l*y-c*m*y,F=e*L+i*S+r*I+o*H;if(F===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);let B=1/F;return t[0]=L*B,t[1]=(T*_*o-m*y*o-T*r*v+i*y*v+m*r*x-i*_*x)*B,t[2]=(l*y*o-T*u*o+T*r*f-i*y*f-l*r*x+i*u*x)*B,t[3]=(m*u*o-l*_*o-m*r*f+i*_*f+l*r*v-i*u*v)*B,t[4]=S*B,t[5]=(p*y*o-M*_*o+M*r*v-e*y*v-p*r*x+e*_*x)*B,t[6]=(M*u*o-c*y*o-M*r*f+e*y*f+c*r*x-e*u*x)*B,t[7]=(c*_*o-p*u*o+p*r*f-e*_*f-c*r*v+e*u*v)*B,t[8]=I*B,t[9]=(M*m*o-p*T*o-M*i*v+e*T*v+p*i*x-e*m*x)*B,t[10]=(c*T*o-M*l*o+M*i*f-e*T*f-c*i*x+e*l*x)*B,t[11]=(p*l*o-c*m*o-p*i*f+e*m*f+c*i*v-e*l*v)*B,t[12]=H*B,t[13]=(p*T*r-M*m*r+M*i*_-e*T*_-p*i*y+e*m*y)*B,t[14]=(M*l*r-c*T*r-M*i*u+e*T*u+c*i*y-e*l*y)*B,t[15]=(c*m*r-p*l*r+p*i*u-e*m*u-c*i*_+e*l*_)*B,this}scale(t){let e=this.elements,i=t.x,r=t.y,o=t.z;return e[0]*=i,e[4]*=r,e[8]*=o,e[1]*=i,e[5]*=r,e[9]*=o,e[2]*=i,e[6]*=r,e[10]*=o,e[3]*=i,e[7]*=r,e[11]*=o,this}getMaxScaleOnAxis(){let t=this.elements,e=t[0]*t[0]+t[1]*t[1]+t[2]*t[2],i=t[4]*t[4]+t[5]*t[5]+t[6]*t[6],r=t[8]*t[8]+t[9]*t[9]+t[10]*t[10];return Math.sqrt(Math.max(e,i,r))}makeTranslation(t,e,i){return t.isVector3?this.set(1,0,0,t.x,0,1,0,t.y,0,0,1,t.z,0,0,0,1):this.set(1,0,0,t,0,1,0,e,0,0,1,i,0,0,0,1),this}makeRotationX(t){let e=Math.cos(t),i=Math.sin(t);return this.set(1,0,0,0,0,e,-i,0,0,i,e,0,0,0,0,1),this}makeRotationY(t){let e=Math.cos(t),i=Math.sin(t);return this.set(e,0,i,0,0,1,0,0,-i,0,e,0,0,0,0,1),this}makeRotationZ(t){let e=Math.cos(t),i=Math.sin(t);return this.set(e,-i,0,0,i,e,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(t,e){let i=Math.cos(e),r=Math.sin(e),o=1-i,c=t.x,l=t.y,u=t.z,f=o*c,p=o*l;return this.set(f*c+i,f*l-r*u,f*u+r*l,0,f*l+r*u,p*l+i,p*u-r*c,0,f*u-r*l,p*u+r*c,o*u*u+i,0,0,0,0,1),this}makeScale(t,e,i){return this.set(t,0,0,0,0,e,0,0,0,0,i,0,0,0,0,1),this}makeShear(t,e,i,r,o,c){return this.set(1,i,o,0,t,1,c,0,e,r,1,0,0,0,0,1),this}compose(t,e,i){let r=this.elements,o=e._x,c=e._y,l=e._z,u=e._w,f=o+o,p=c+c,m=l+l,_=o*f,v=o*p,M=o*m,T=c*p,y=c*m,x=l*m,L=u*f,S=u*p,I=u*m,H=i.x,F=i.y,B=i.z;return r[0]=(1-(T+x))*H,r[1]=(v+I)*H,r[2]=(M-S)*H,r[3]=0,r[4]=(v-I)*F,r[5]=(1-(_+x))*F,r[6]=(y+L)*F,r[7]=0,r[8]=(M+S)*B,r[9]=(y-L)*B,r[10]=(1-(_+T))*B,r[11]=0,r[12]=t.x,r[13]=t.y,r[14]=t.z,r[15]=1,this}decompose(t,e,i){let r=this.elements,o=ki.set(r[0],r[1],r[2]).length(),c=ki.set(r[4],r[5],r[6]).length(),l=ki.set(r[8],r[9],r[10]).length();this.determinant()<0&&(o=-o),t.x=r[12],t.y=r[13],t.z=r[14],gn.copy(this);let f=1/o,p=1/c,m=1/l;return gn.elements[0]*=f,gn.elements[1]*=f,gn.elements[2]*=f,gn.elements[4]*=p,gn.elements[5]*=p,gn.elements[6]*=p,gn.elements[8]*=m,gn.elements[9]*=m,gn.elements[10]*=m,e.setFromRotationMatrix(gn),i.x=o,i.y=c,i.z=l,this}makePerspective(t,e,i,r,o,c,l=Vn){let u=this.elements,f=2*o/(e-t),p=2*o/(i-r),m=(e+t)/(e-t),_=(i+r)/(i-r),v,M;if(l===Vn)v=-(c+o)/(c-o),M=-2*c*o/(c-o);else if(l===zr)v=-c/(c-o),M=-c*o/(c-o);else throw new Error("THREE.Matrix4.makePerspective(): Invalid coordinate system: "+l);return u[0]=f,u[4]=0,u[8]=m,u[12]=0,u[1]=0,u[5]=p,u[9]=_,u[13]=0,u[2]=0,u[6]=0,u[10]=v,u[14]=M,u[3]=0,u[7]=0,u[11]=-1,u[15]=0,this}makeOrthographic(t,e,i,r,o,c,l=Vn){let u=this.elements,f=1/(e-t),p=1/(i-r),m=1/(c-o),_=(e+t)*f,v=(i+r)*p,M,T;if(l===Vn)M=(c+o)*m,T=-2*m;else if(l===zr)M=o*m,T=-1*m;else throw new Error("THREE.Matrix4.makeOrthographic(): Invalid coordinate system: "+l);return u[0]=2*f,u[4]=0,u[8]=0,u[12]=-_,u[1]=0,u[5]=2*p,u[9]=0,u[13]=-v,u[2]=0,u[6]=0,u[10]=T,u[14]=-M,u[3]=0,u[7]=0,u[11]=0,u[15]=1,this}equals(t){let e=this.elements,i=t.elements;for(let r=0;r<16;r++)if(e[r]!==i[r])return!1;return!0}fromArray(t,e=0){for(let i=0;i<16;i++)this.elements[i]=t[i+e];return this}toArray(t=[],e=0){let i=this.elements;return t[e]=i[0],t[e+1]=i[1],t[e+2]=i[2],t[e+3]=i[3],t[e+4]=i[4],t[e+5]=i[5],t[e+6]=i[6],t[e+7]=i[7],t[e+8]=i[8],t[e+9]=i[9],t[e+10]=i[10],t[e+11]=i[11],t[e+12]=i[12],t[e+13]=i[13],t[e+14]=i[14],t[e+15]=i[15],t}},ki=new Y,gn=new ve,Lf=new Y(0,0,0),Df=new Y(1,1,1),Zn=new Y,hr=new Y,rn=new Y,cc=new ve,hc=new Mn,cs=class n{constructor(t=0,e=0,i=0,r=n.DEFAULT_ORDER){this.isEuler=!0,this._x=t,this._y=e,this._z=i,this._order=r}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get order(){return this._order}set order(t){this._order=t,this._onChangeCallback()}set(t,e,i,r=this._order){return this._x=t,this._y=e,this._z=i,this._order=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(t){return this._x=t._x,this._y=t._y,this._z=t._z,this._order=t._order,this._onChangeCallback(),this}setFromRotationMatrix(t,e=this._order,i=!0){let r=t.elements,o=r[0],c=r[4],l=r[8],u=r[1],f=r[5],p=r[9],m=r[2],_=r[6],v=r[10];switch(e){case"XYZ":this._y=Math.asin(ze(l,-1,1)),Math.abs(l)<.9999999?(this._x=Math.atan2(-p,v),this._z=Math.atan2(-c,o)):(this._x=Math.atan2(_,f),this._z=0);break;case"YXZ":this._x=Math.asin(-ze(p,-1,1)),Math.abs(p)<.9999999?(this._y=Math.atan2(l,v),this._z=Math.atan2(u,f)):(this._y=Math.atan2(-m,o),this._z=0);break;case"ZXY":this._x=Math.asin(ze(_,-1,1)),Math.abs(_)<.9999999?(this._y=Math.atan2(-m,v),this._z=Math.atan2(-c,f)):(this._y=0,this._z=Math.atan2(u,o));break;case"ZYX":this._y=Math.asin(-ze(m,-1,1)),Math.abs(m)<.9999999?(this._x=Math.atan2(_,v),this._z=Math.atan2(u,o)):(this._x=0,this._z=Math.atan2(-c,f));break;case"YZX":this._z=Math.asin(ze(u,-1,1)),Math.abs(u)<.9999999?(this._x=Math.atan2(-p,f),this._y=Math.atan2(-m,o)):(this._x=0,this._y=Math.atan2(l,v));break;case"XZY":this._z=Math.asin(-ze(c,-1,1)),Math.abs(c)<.9999999?(this._x=Math.atan2(_,f),this._y=Math.atan2(l,o)):(this._x=Math.atan2(-p,v),this._y=0);break;default:console.warn("THREE.Euler: .setFromRotationMatrix() encountered an unknown order: "+e)}return this._order=e,i===!0&&this._onChangeCallback(),this}setFromQuaternion(t,e,i){return cc.makeRotationFromQuaternion(t),this.setFromRotationMatrix(cc,e,i)}setFromVector3(t,e=this._order){return this.set(t.x,t.y,t.z,e)}reorder(t){return hc.setFromEuler(this),this.setFromQuaternion(hc,t)}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._order===this._order}fromArray(t){return this._x=t[0],this._y=t[1],this._z=t[2],t[3]!==void 0&&(this._order=t[3]),this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._order,t}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}};cs.DEFAULT_ORDER="XYZ";var Fs=class{constructor(){this.mask=1}set(t){this.mask=(1<<t|0)>>>0}enable(t){this.mask|=1<<t|0}enableAll(){this.mask=-1}toggle(t){this.mask^=1<<t|0}disable(t){this.mask&=~(1<<t|0)}disableAll(){this.mask=0}test(t){return(this.mask&t.mask)!==0}isEnabled(t){return(this.mask&(1<<t|0))!==0}},Nf=0,uc=new Y,Vi=new Mn,On=new ve,ur=new Y,Ps=new Y,Of=new Y,Uf=new Mn,fc=new Y(1,0,0),dc=new Y(0,1,0),pc=new Y(0,0,1),Ff={type:"added"},Bf={type:"removed"},Ye=class n extends wn{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:Nf++}),this.uuid=Ci(),this.name="",this.type="Object3D",this.parent=null,this.children=[],this.up=n.DEFAULT_UP.clone();let t=new Y,e=new cs,i=new Mn,r=new Y(1,1,1);function o(){i.setFromEuler(e,!1)}function c(){e.setFromQuaternion(i,void 0,!1)}e._onChange(o),i._onChange(c),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:t},rotation:{configurable:!0,enumerable:!0,value:e},quaternion:{configurable:!0,enumerable:!0,value:i},scale:{configurable:!0,enumerable:!0,value:r},modelViewMatrix:{value:new ve},normalMatrix:{value:new ce}}),this.matrix=new ve,this.matrixWorld=new ve,this.matrixAutoUpdate=n.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=n.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new Fs,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.userData={}}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(t){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(t),this.matrix.decompose(this.position,this.quaternion,this.scale)}applyQuaternion(t){return this.quaternion.premultiply(t),this}setRotationFromAxisAngle(t,e){this.quaternion.setFromAxisAngle(t,e)}setRotationFromEuler(t){this.quaternion.setFromEuler(t,!0)}setRotationFromMatrix(t){this.quaternion.setFromRotationMatrix(t)}setRotationFromQuaternion(t){this.quaternion.copy(t)}rotateOnAxis(t,e){return Vi.setFromAxisAngle(t,e),this.quaternion.multiply(Vi),this}rotateOnWorldAxis(t,e){return Vi.setFromAxisAngle(t,e),this.quaternion.premultiply(Vi),this}rotateX(t){return this.rotateOnAxis(fc,t)}rotateY(t){return this.rotateOnAxis(dc,t)}rotateZ(t){return this.rotateOnAxis(pc,t)}translateOnAxis(t,e){return uc.copy(t).applyQuaternion(this.quaternion),this.position.add(uc.multiplyScalar(e)),this}translateX(t){return this.translateOnAxis(fc,t)}translateY(t){return this.translateOnAxis(dc,t)}translateZ(t){return this.translateOnAxis(pc,t)}localToWorld(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(this.matrixWorld)}worldToLocal(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(On.copy(this.matrixWorld).invert())}lookAt(t,e,i){t.isVector3?ur.copy(t):ur.set(t,e,i);let r=this.parent;this.updateWorldMatrix(!0,!1),Ps.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?On.lookAt(Ps,ur,this.up):On.lookAt(ur,Ps,this.up),this.quaternion.setFromRotationMatrix(On),r&&(On.extractRotation(r.matrixWorld),Vi.setFromRotationMatrix(On),this.quaternion.premultiply(Vi.invert()))}add(t){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.add(arguments[e]);return this}return t===this?(console.error("THREE.Object3D.add: object can't be added as a child of itself.",t),this):(t&&t.isObject3D?(t.parent!==null&&t.parent.remove(t),t.parent=this,this.children.push(t),t.dispatchEvent(Ff)):console.error("THREE.Object3D.add: object not an instance of THREE.Object3D.",t),this)}remove(t){if(arguments.length>1){for(let i=0;i<arguments.length;i++)this.remove(arguments[i]);return this}let e=this.children.indexOf(t);return e!==-1&&(t.parent=null,this.children.splice(e,1),t.dispatchEvent(Bf)),this}removeFromParent(){let t=this.parent;return t!==null&&t.remove(this),this}clear(){return this.remove(...this.children)}attach(t){return this.updateWorldMatrix(!0,!1),On.copy(this.matrixWorld).invert(),t.parent!==null&&(t.parent.updateWorldMatrix(!0,!1),On.multiply(t.parent.matrixWorld)),t.applyMatrix4(On),this.add(t),t.updateWorldMatrix(!1,!0),this}getObjectById(t){return this.getObjectByProperty("id",t)}getObjectByName(t){return this.getObjectByProperty("name",t)}getObjectByProperty(t,e){if(this[t]===e)return this;for(let i=0,r=this.children.length;i<r;i++){let c=this.children[i].getObjectByProperty(t,e);if(c!==void 0)return c}}getObjectsByProperty(t,e,i=[]){this[t]===e&&i.push(this);let r=this.children;for(let o=0,c=r.length;o<c;o++)r[o].getObjectsByProperty(t,e,i);return i}getWorldPosition(t){return this.updateWorldMatrix(!0,!1),t.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(Ps,t,Of),t}getWorldScale(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(Ps,Uf,t),t}getWorldDirection(t){this.updateWorldMatrix(!0,!1);let e=this.matrixWorld.elements;return t.set(e[8],e[9],e[10]).normalize()}raycast(){}traverse(t){t(this);let e=this.children;for(let i=0,r=e.length;i<r;i++)e[i].traverse(t)}traverseVisible(t){if(this.visible===!1)return;t(this);let e=this.children;for(let i=0,r=e.length;i<r;i++)e[i].traverseVisible(t)}traverseAncestors(t){let e=this.parent;e!==null&&(t(e),e.traverseAncestors(t))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale),this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(t){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||t)&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix),this.matrixWorldNeedsUpdate=!1,t=!0);let e=this.children;for(let i=0,r=e.length;i<r;i++){let o=e[i];(o.matrixWorldAutoUpdate===!0||t===!0)&&o.updateMatrixWorld(t)}}updateWorldMatrix(t,e){let i=this.parent;if(t===!0&&i!==null&&i.matrixWorldAutoUpdate===!0&&i.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix),e===!0){let r=this.children;for(let o=0,c=r.length;o<c;o++){let l=r[o];l.matrixWorldAutoUpdate===!0&&l.updateWorldMatrix(!1,!0)}}}toJSON(t){let e=t===void 0||typeof t=="string",i={};e&&(t={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},i.metadata={version:4.6,type:"Object",generator:"Object3D.toJSON"});let r={};r.uuid=this.uuid,r.type=this.type,this.name!==""&&(r.name=this.name),this.castShadow===!0&&(r.castShadow=!0),this.receiveShadow===!0&&(r.receiveShadow=!0),this.visible===!1&&(r.visible=!1),this.frustumCulled===!1&&(r.frustumCulled=!1),this.renderOrder!==0&&(r.renderOrder=this.renderOrder),Object.keys(this.userData).length>0&&(r.userData=this.userData),r.layers=this.layers.mask,r.matrix=this.matrix.toArray(),r.up=this.up.toArray(),this.matrixAutoUpdate===!1&&(r.matrixAutoUpdate=!1),this.isInstancedMesh&&(r.type="InstancedMesh",r.count=this.count,r.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(r.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(r.type="BatchedMesh",r.perObjectFrustumCulled=this.perObjectFrustumCulled,r.sortObjects=this.sortObjects,r.drawRanges=this._drawRanges,r.reservedRanges=this._reservedRanges,r.visibility=this._visibility,r.active=this._active,r.bounds=this._bounds.map(l=>({boxInitialized:l.boxInitialized,boxMin:l.box.min.toArray(),boxMax:l.box.max.toArray(),sphereInitialized:l.sphereInitialized,sphereRadius:l.sphere.radius,sphereCenter:l.sphere.center.toArray()})),r.maxGeometryCount=this._maxGeometryCount,r.maxVertexCount=this._maxVertexCount,r.maxIndexCount=this._maxIndexCount,r.geometryInitialized=this._geometryInitialized,r.geometryCount=this._geometryCount,r.matricesTexture=this._matricesTexture.toJSON(t),this.boundingSphere!==null&&(r.boundingSphere={center:r.boundingSphere.center.toArray(),radius:r.boundingSphere.radius}),this.boundingBox!==null&&(r.boundingBox={min:r.boundingBox.min.toArray(),max:r.boundingBox.max.toArray()}));function o(l,u){return l[u.uuid]===void 0&&(l[u.uuid]=u.toJSON(t)),u.uuid}if(this.isScene)this.background&&(this.background.isColor?r.background=this.background.toJSON():this.background.isTexture&&(r.background=this.background.toJSON(t).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(r.environment=this.environment.toJSON(t).uuid);else if(this.isMesh||this.isLine||this.isPoints){r.geometry=o(t.geometries,this.geometry);let l=this.geometry.parameters;if(l!==void 0&&l.shapes!==void 0){let u=l.shapes;if(Array.isArray(u))for(let f=0,p=u.length;f<p;f++){let m=u[f];o(t.shapes,m)}else o(t.shapes,u)}}if(this.isSkinnedMesh&&(r.bindMode=this.bindMode,r.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(o(t.skeletons,this.skeleton),r.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){let l=[];for(let u=0,f=this.material.length;u<f;u++)l.push(o(t.materials,this.material[u]));r.material=l}else r.material=o(t.materials,this.material);if(this.children.length>0){r.children=[];for(let l=0;l<this.children.length;l++)r.children.push(this.children[l].toJSON(t).object)}if(this.animations.length>0){r.animations=[];for(let l=0;l<this.animations.length;l++){let u=this.animations[l];r.animations.push(o(t.animations,u))}}if(e){let l=c(t.geometries),u=c(t.materials),f=c(t.textures),p=c(t.images),m=c(t.shapes),_=c(t.skeletons),v=c(t.animations),M=c(t.nodes);l.length>0&&(i.geometries=l),u.length>0&&(i.materials=u),f.length>0&&(i.textures=f),p.length>0&&(i.images=p),m.length>0&&(i.shapes=m),_.length>0&&(i.skeletons=_),v.length>0&&(i.animations=v),M.length>0&&(i.nodes=M)}return i.object=r,i;function c(l){let u=[];for(let f in l){let p=l[f];delete p.metadata,u.push(p)}return u}}clone(t){return new this.constructor().copy(this,t)}copy(t,e=!0){if(this.name=t.name,this.up.copy(t.up),this.position.copy(t.position),this.rotation.order=t.rotation.order,this.quaternion.copy(t.quaternion),this.scale.copy(t.scale),this.matrix.copy(t.matrix),this.matrixWorld.copy(t.matrixWorld),this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrixWorldAutoUpdate=t.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=t.matrixWorldNeedsUpdate,this.layers.mask=t.layers.mask,this.visible=t.visible,this.castShadow=t.castShadow,this.receiveShadow=t.receiveShadow,this.frustumCulled=t.frustumCulled,this.renderOrder=t.renderOrder,this.animations=t.animations.slice(),this.userData=JSON.parse(JSON.stringify(t.userData)),e===!0)for(let i=0;i<t.children.length;i++){let r=t.children[i];this.add(r.clone())}return this}};Ye.DEFAULT_UP=new Y(0,1,0);Ye.DEFAULT_MATRIX_AUTO_UPDATE=!0;Ye.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;var _n=new Y,Un=new Y,Go=new Y,Fn=new Y,Hi=new Y,Gi=new Y,mc=new Y,Xo=new Y,Wo=new Y,Yo=new Y,gi=class n{constructor(t=new Y,e=new Y,i=new Y){this.a=t,this.b=e,this.c=i}static getNormal(t,e,i,r){r.subVectors(i,e),_n.subVectors(t,e),r.cross(_n);let o=r.lengthSq();return o>0?r.multiplyScalar(1/Math.sqrt(o)):r.set(0,0,0)}static getBarycoord(t,e,i,r,o){_n.subVectors(r,e),Un.subVectors(i,e),Go.subVectors(t,e);let c=_n.dot(_n),l=_n.dot(Un),u=_n.dot(Go),f=Un.dot(Un),p=Un.dot(Go),m=c*f-l*l;if(m===0)return o.set(0,0,0),null;let _=1/m,v=(f*u-l*p)*_,M=(c*p-l*u)*_;return o.set(1-v-M,M,v)}static containsPoint(t,e,i,r){return this.getBarycoord(t,e,i,r,Fn)===null?!1:Fn.x>=0&&Fn.y>=0&&Fn.x+Fn.y<=1}static getInterpolation(t,e,i,r,o,c,l,u){return this.getBarycoord(t,e,i,r,Fn)===null?(u.x=0,u.y=0,"z"in u&&(u.z=0),"w"in u&&(u.w=0),null):(u.setScalar(0),u.addScaledVector(o,Fn.x),u.addScaledVector(c,Fn.y),u.addScaledVector(l,Fn.z),u)}static isFrontFacing(t,e,i,r){return _n.subVectors(i,e),Un.subVectors(t,e),_n.cross(Un).dot(r)<0}set(t,e,i){return this.a.copy(t),this.b.copy(e),this.c.copy(i),this}setFromPointsAndIndices(t,e,i,r){return this.a.copy(t[e]),this.b.copy(t[i]),this.c.copy(t[r]),this}setFromAttributeAndIndices(t,e,i,r){return this.a.fromBufferAttribute(t,e),this.b.fromBufferAttribute(t,i),this.c.fromBufferAttribute(t,r),this}clone(){return new this.constructor().copy(this)}copy(t){return this.a.copy(t.a),this.b.copy(t.b),this.c.copy(t.c),this}getArea(){return _n.subVectors(this.c,this.b),Un.subVectors(this.a,this.b),_n.cross(Un).length()*.5}getMidpoint(t){return t.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(t){return n.getNormal(this.a,this.b,this.c,t)}getPlane(t){return t.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(t,e){return n.getBarycoord(t,this.a,this.b,this.c,e)}getInterpolation(t,e,i,r,o){return n.getInterpolation(t,this.a,this.b,this.c,e,i,r,o)}containsPoint(t){return n.containsPoint(t,this.a,this.b,this.c)}isFrontFacing(t){return n.isFrontFacing(this.a,this.b,this.c,t)}intersectsBox(t){return t.intersectsTriangle(this)}closestPointToPoint(t,e){let i=this.a,r=this.b,o=this.c,c,l;Hi.subVectors(r,i),Gi.subVectors(o,i),Xo.subVectors(t,i);let u=Hi.dot(Xo),f=Gi.dot(Xo);if(u<=0&&f<=0)return e.copy(i);Wo.subVectors(t,r);let p=Hi.dot(Wo),m=Gi.dot(Wo);if(p>=0&&m<=p)return e.copy(r);let _=u*m-p*f;if(_<=0&&u>=0&&p<=0)return c=u/(u-p),e.copy(i).addScaledVector(Hi,c);Yo.subVectors(t,o);let v=Hi.dot(Yo),M=Gi.dot(Yo);if(M>=0&&v<=M)return e.copy(o);let T=v*f-u*M;if(T<=0&&f>=0&&M<=0)return l=f/(f-M),e.copy(i).addScaledVector(Gi,l);let y=p*M-v*m;if(y<=0&&m-p>=0&&v-M>=0)return mc.subVectors(o,r),l=(m-p)/(m-p+(v-M)),e.copy(r).addScaledVector(mc,l);let x=1/(y+T+_);return c=T*x,l=_*x,e.copy(i).addScaledVector(Hi,c).addScaledVector(Gi,l)}equals(t){return t.a.equals(this.a)&&t.b.equals(this.b)&&t.c.equals(this.c)}},yh={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},Jn={h:0,s:0,l:0},fr={h:0,s:0,l:0};function qo(n,t,e){return e<0&&(e+=1),e>1&&(e-=1),e<1/6?n+(t-n)*6*e:e<1/2?t:e<2/3?n+(t-n)*6*(2/3-e):n}var ie=class{constructor(t,e,i){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(t,e,i)}set(t,e,i){if(e===void 0&&i===void 0){let r=t;r&&r.isColor?this.copy(r):typeof r=="number"?this.setHex(r):typeof r=="string"&&this.setStyle(r)}else this.setRGB(t,e,i);return this}setScalar(t){return this.r=t,this.g=t,this.b=t,this}setHex(t,e=De){return t=Math.floor(t),this.r=(t>>16&255)/255,this.g=(t>>8&255)/255,this.b=(t&255)/255,me.toWorkingColorSpace(this,e),this}setRGB(t,e,i,r=me.workingColorSpace){return this.r=t,this.g=e,this.b=i,me.toWorkingColorSpace(this,r),this}setHSL(t,e,i,r=me.workingColorSpace){if(t=nl(t,1),e=ze(e,0,1),i=ze(i,0,1),e===0)this.r=this.g=this.b=i;else{let o=i<=.5?i*(1+e):i+e-i*e,c=2*i-o;this.r=qo(c,o,t+1/3),this.g=qo(c,o,t),this.b=qo(c,o,t-1/3)}return me.toWorkingColorSpace(this,r),this}setStyle(t,e=De){function i(o){o!==void 0&&parseFloat(o)<1&&console.warn("THREE.Color: Alpha component of "+t+" will be ignored.")}let r;if(r=/^(\w+)\(([^\)]*)\)/.exec(t)){let o,c=r[1],l=r[2];switch(c){case"rgb":case"rgba":if(o=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(l))return i(o[4]),this.setRGB(Math.min(255,parseInt(o[1],10))/255,Math.min(255,parseInt(o[2],10))/255,Math.min(255,parseInt(o[3],10))/255,e);if(o=/^\s*(\d+)\%\s*,\s*(\d+)\%\s*,\s*(\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(l))return i(o[4]),this.setRGB(Math.min(100,parseInt(o[1],10))/100,Math.min(100,parseInt(o[2],10))/100,Math.min(100,parseInt(o[3],10))/100,e);break;case"hsl":case"hsla":if(o=/^\s*(\d*\.?\d+)\s*,\s*(\d*\.?\d+)\%\s*,\s*(\d*\.?\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(l))return i(o[4]),this.setHSL(parseFloat(o[1])/360,parseFloat(o[2])/100,parseFloat(o[3])/100,e);break;default:console.warn("THREE.Color: Unknown color model "+t)}}else if(r=/^\#([A-Fa-f\d]+)$/.exec(t)){let o=r[1],c=o.length;if(c===3)return this.setRGB(parseInt(o.charAt(0),16)/15,parseInt(o.charAt(1),16)/15,parseInt(o.charAt(2),16)/15,e);if(c===6)return this.setHex(parseInt(o,16),e);console.warn("THREE.Color: Invalid hex color "+t)}else if(t&&t.length>0)return this.setColorName(t,e);return this}setColorName(t,e=De){let i=yh[t.toLowerCase()];return i!==void 0?this.setHex(i,e):console.warn("THREE.Color: Unknown color "+t),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(t){return this.r=t.r,this.g=t.g,this.b=t.b,this}copySRGBToLinear(t){return this.r=ss(t.r),this.g=ss(t.g),this.b=ss(t.b),this}copyLinearToSRGB(t){return this.r=Oo(t.r),this.g=Oo(t.g),this.b=Oo(t.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(t=De){return me.fromWorkingColorSpace(Xe.copy(this),t),Math.round(ze(Xe.r*255,0,255))*65536+Math.round(ze(Xe.g*255,0,255))*256+Math.round(ze(Xe.b*255,0,255))}getHexString(t=De){return("000000"+this.getHex(t).toString(16)).slice(-6)}getHSL(t,e=me.workingColorSpace){me.fromWorkingColorSpace(Xe.copy(this),e);let i=Xe.r,r=Xe.g,o=Xe.b,c=Math.max(i,r,o),l=Math.min(i,r,o),u,f,p=(l+c)/2;if(l===c)u=0,f=0;else{let m=c-l;switch(f=p<=.5?m/(c+l):m/(2-c-l),c){case i:u=(r-o)/m+(r<o?6:0);break;case r:u=(o-i)/m+2;break;case o:u=(i-r)/m+4;break}u/=6}return t.h=u,t.s=f,t.l=p,t}getRGB(t,e=me.workingColorSpace){return me.fromWorkingColorSpace(Xe.copy(this),e),t.r=Xe.r,t.g=Xe.g,t.b=Xe.b,t}getStyle(t=De){me.fromWorkingColorSpace(Xe.copy(this),t);let e=Xe.r,i=Xe.g,r=Xe.b;return t!==De?`color(${t} ${e.toFixed(3)} ${i.toFixed(3)} ${r.toFixed(3)})`:`rgb(${Math.round(e*255)},${Math.round(i*255)},${Math.round(r*255)})`}offsetHSL(t,e,i){return this.getHSL(Jn),this.setHSL(Jn.h+t,Jn.s+e,Jn.l+i)}add(t){return this.r+=t.r,this.g+=t.g,this.b+=t.b,this}addColors(t,e){return this.r=t.r+e.r,this.g=t.g+e.g,this.b=t.b+e.b,this}addScalar(t){return this.r+=t,this.g+=t,this.b+=t,this}sub(t){return this.r=Math.max(0,this.r-t.r),this.g=Math.max(0,this.g-t.g),this.b=Math.max(0,this.b-t.b),this}multiply(t){return this.r*=t.r,this.g*=t.g,this.b*=t.b,this}multiplyScalar(t){return this.r*=t,this.g*=t,this.b*=t,this}lerp(t,e){return this.r+=(t.r-this.r)*e,this.g+=(t.g-this.g)*e,this.b+=(t.b-this.b)*e,this}lerpColors(t,e,i){return this.r=t.r+(e.r-t.r)*i,this.g=t.g+(e.g-t.g)*i,this.b=t.b+(e.b-t.b)*i,this}lerpHSL(t,e){this.getHSL(Jn),t.getHSL(fr);let i=Is(Jn.h,fr.h,e),r=Is(Jn.s,fr.s,e),o=Is(Jn.l,fr.l,e);return this.setHSL(i,r,o),this}setFromVector3(t){return this.r=t.x,this.g=t.y,this.b=t.z,this}applyMatrix3(t){let e=this.r,i=this.g,r=this.b,o=t.elements;return this.r=o[0]*e+o[3]*i+o[6]*r,this.g=o[1]*e+o[4]*i+o[7]*r,this.b=o[2]*e+o[5]*i+o[8]*r,this}equals(t){return t.r===this.r&&t.g===this.g&&t.b===this.b}fromArray(t,e=0){return this.r=t[e],this.g=t[e+1],this.b=t[e+2],this}toArray(t=[],e=0){return t[e]=this.r,t[e+1]=this.g,t[e+2]=this.b,t}fromBufferAttribute(t,e){return this.r=t.getX(e),this.g=t.getY(e),this.b=t.getZ(e),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}},Xe=new ie;ie.NAMES=yh;var zf=0,ii=class extends wn{constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:zf++}),this.uuid=Ci(),this.name="",this.type="Material",this.blending=es,this.side=ei,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=la,this.blendDst=ca,this.blendEquation=di,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new ie(0,0,0),this.blendAlpha=0,this.depthFunc=Dr,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=ec,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=zn,this.stencilZFail=zn,this.stencilZPass=zn,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(t){this._alphaTest>0!=t>0&&this.version++,this._alphaTest=t}onBuild(){}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(t){if(t!==void 0)for(let e in t){let i=t[e];if(i===void 0){console.warn(`THREE.Material: parameter '${e}' has value of undefined.`);continue}let r=this[e];if(r===void 0){console.warn(`THREE.Material: '${e}' is not a property of THREE.${this.type}.`);continue}r&&r.isColor?r.set(i):r&&r.isVector3&&i&&i.isVector3?r.copy(i):this[e]=i}}toJSON(t){let e=t===void 0||typeof t=="string";e&&(t={textures:{},images:{}});let i={metadata:{version:4.6,type:"Material",generator:"Material.toJSON"}};i.uuid=this.uuid,i.type=this.type,this.name!==""&&(i.name=this.name),this.color&&this.color.isColor&&(i.color=this.color.getHex()),this.roughness!==void 0&&(i.roughness=this.roughness),this.metalness!==void 0&&(i.metalness=this.metalness),this.sheen!==void 0&&(i.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(i.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(i.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(i.emissive=this.emissive.getHex()),this.emissiveIntensity&&this.emissiveIntensity!==1&&(i.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(i.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(i.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(i.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(i.shininess=this.shininess),this.clearcoat!==void 0&&(i.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(i.clearcoatRoughness=this.clearcoatRoughness),this.clearcoatMap&&this.clearcoatMap.isTexture&&(i.clearcoatMap=this.clearcoatMap.toJSON(t).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(i.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(t).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(i.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(t).uuid,i.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.iridescence!==void 0&&(i.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(i.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessRange!==void 0&&(i.iridescenceThicknessRange=this.iridescenceThicknessRange),this.iridescenceMap&&this.iridescenceMap.isTexture&&(i.iridescenceMap=this.iridescenceMap.toJSON(t).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(i.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(t).uuid),this.anisotropy!==void 0&&(i.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(i.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(i.anisotropyMap=this.anisotropyMap.toJSON(t).uuid),this.map&&this.map.isTexture&&(i.map=this.map.toJSON(t).uuid),this.matcap&&this.matcap.isTexture&&(i.matcap=this.matcap.toJSON(t).uuid),this.alphaMap&&this.alphaMap.isTexture&&(i.alphaMap=this.alphaMap.toJSON(t).uuid),this.lightMap&&this.lightMap.isTexture&&(i.lightMap=this.lightMap.toJSON(t).uuid,i.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(i.aoMap=this.aoMap.toJSON(t).uuid,i.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(i.bumpMap=this.bumpMap.toJSON(t).uuid,i.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(i.normalMap=this.normalMap.toJSON(t).uuid,i.normalMapType=this.normalMapType,i.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(i.displacementMap=this.displacementMap.toJSON(t).uuid,i.displacementScale=this.displacementScale,i.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(i.roughnessMap=this.roughnessMap.toJSON(t).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(i.metalnessMap=this.metalnessMap.toJSON(t).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(i.emissiveMap=this.emissiveMap.toJSON(t).uuid),this.specularMap&&this.specularMap.isTexture&&(i.specularMap=this.specularMap.toJSON(t).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(i.specularIntensityMap=this.specularIntensityMap.toJSON(t).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(i.specularColorMap=this.specularColorMap.toJSON(t).uuid),this.envMap&&this.envMap.isTexture&&(i.envMap=this.envMap.toJSON(t).uuid,this.combine!==void 0&&(i.combine=this.combine)),this.envMapIntensity!==void 0&&(i.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(i.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(i.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(i.gradientMap=this.gradientMap.toJSON(t).uuid),this.transmission!==void 0&&(i.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(i.transmissionMap=this.transmissionMap.toJSON(t).uuid),this.thickness!==void 0&&(i.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(i.thicknessMap=this.thicknessMap.toJSON(t).uuid),this.attenuationDistance!==void 0&&this.attenuationDistance!==1/0&&(i.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(i.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(i.size=this.size),this.shadowSide!==null&&(i.shadowSide=this.shadowSide),this.sizeAttenuation!==void 0&&(i.sizeAttenuation=this.sizeAttenuation),this.blending!==es&&(i.blending=this.blending),this.side!==ei&&(i.side=this.side),this.vertexColors===!0&&(i.vertexColors=!0),this.opacity<1&&(i.opacity=this.opacity),this.transparent===!0&&(i.transparent=!0),this.blendSrc!==la&&(i.blendSrc=this.blendSrc),this.blendDst!==ca&&(i.blendDst=this.blendDst),this.blendEquation!==di&&(i.blendEquation=this.blendEquation),this.blendSrcAlpha!==null&&(i.blendSrcAlpha=this.blendSrcAlpha),this.blendDstAlpha!==null&&(i.blendDstAlpha=this.blendDstAlpha),this.blendEquationAlpha!==null&&(i.blendEquationAlpha=this.blendEquationAlpha),this.blendColor&&this.blendColor.isColor&&(i.blendColor=this.blendColor.getHex()),this.blendAlpha!==0&&(i.blendAlpha=this.blendAlpha),this.depthFunc!==Dr&&(i.depthFunc=this.depthFunc),this.depthTest===!1&&(i.depthTest=this.depthTest),this.depthWrite===!1&&(i.depthWrite=this.depthWrite),this.colorWrite===!1&&(i.colorWrite=this.colorWrite),this.stencilWriteMask!==255&&(i.stencilWriteMask=this.stencilWriteMask),this.stencilFunc!==ec&&(i.stencilFunc=this.stencilFunc),this.stencilRef!==0&&(i.stencilRef=this.stencilRef),this.stencilFuncMask!==255&&(i.stencilFuncMask=this.stencilFuncMask),this.stencilFail!==zn&&(i.stencilFail=this.stencilFail),this.stencilZFail!==zn&&(i.stencilZFail=this.stencilZFail),this.stencilZPass!==zn&&(i.stencilZPass=this.stencilZPass),this.stencilWrite===!0&&(i.stencilWrite=this.stencilWrite),this.rotation!==void 0&&this.rotation!==0&&(i.rotation=this.rotation),this.polygonOffset===!0&&(i.polygonOffset=!0),this.polygonOffsetFactor!==0&&(i.polygonOffsetFactor=this.polygonOffsetFactor),this.polygonOffsetUnits!==0&&(i.polygonOffsetUnits=this.polygonOffsetUnits),this.linewidth!==void 0&&this.linewidth!==1&&(i.linewidth=this.linewidth),this.dashSize!==void 0&&(i.dashSize=this.dashSize),this.gapSize!==void 0&&(i.gapSize=this.gapSize),this.scale!==void 0&&(i.scale=this.scale),this.dithering===!0&&(i.dithering=!0),this.alphaTest>0&&(i.alphaTest=this.alphaTest),this.alphaHash===!0&&(i.alphaHash=!0),this.alphaToCoverage===!0&&(i.alphaToCoverage=!0),this.premultipliedAlpha===!0&&(i.premultipliedAlpha=!0),this.forceSinglePass===!0&&(i.forceSinglePass=!0),this.wireframe===!0&&(i.wireframe=!0),this.wireframeLinewidth>1&&(i.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!=="round"&&(i.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!=="round"&&(i.wireframeLinejoin=this.wireframeLinejoin),this.flatShading===!0&&(i.flatShading=!0),this.visible===!1&&(i.visible=!1),this.toneMapped===!1&&(i.toneMapped=!1),this.fog===!1&&(i.fog=!1),Object.keys(this.userData).length>0&&(i.userData=this.userData);function r(o){let c=[];for(let l in o){let u=o[l];delete u.metadata,c.push(u)}return c}if(e){let o=r(t.textures),c=r(t.images);o.length>0&&(i.textures=o),c.length>0&&(i.images=c)}return i}clone(){return new this.constructor().copy(this)}copy(t){this.name=t.name,this.blending=t.blending,this.side=t.side,this.vertexColors=t.vertexColors,this.opacity=t.opacity,this.transparent=t.transparent,this.blendSrc=t.blendSrc,this.blendDst=t.blendDst,this.blendEquation=t.blendEquation,this.blendSrcAlpha=t.blendSrcAlpha,this.blendDstAlpha=t.blendDstAlpha,this.blendEquationAlpha=t.blendEquationAlpha,this.blendColor.copy(t.blendColor),this.blendAlpha=t.blendAlpha,this.depthFunc=t.depthFunc,this.depthTest=t.depthTest,this.depthWrite=t.depthWrite,this.stencilWriteMask=t.stencilWriteMask,this.stencilFunc=t.stencilFunc,this.stencilRef=t.stencilRef,this.stencilFuncMask=t.stencilFuncMask,this.stencilFail=t.stencilFail,this.stencilZFail=t.stencilZFail,this.stencilZPass=t.stencilZPass,this.stencilWrite=t.stencilWrite;let e=t.clippingPlanes,i=null;if(e!==null){let r=e.length;i=new Array(r);for(let o=0;o!==r;++o)i[o]=e[o].clone()}return this.clippingPlanes=i,this.clipIntersection=t.clipIntersection,this.clipShadows=t.clipShadows,this.shadowSide=t.shadowSide,this.colorWrite=t.colorWrite,this.precision=t.precision,this.polygonOffset=t.polygonOffset,this.polygonOffsetFactor=t.polygonOffsetFactor,this.polygonOffsetUnits=t.polygonOffsetUnits,this.dithering=t.dithering,this.alphaTest=t.alphaTest,this.alphaHash=t.alphaHash,this.alphaToCoverage=t.alphaToCoverage,this.premultipliedAlpha=t.premultipliedAlpha,this.forceSinglePass=t.forceSinglePass,this.visible=t.visible,this.toneMapped=t.toneMapped,this.userData=JSON.parse(JSON.stringify(t.userData)),this}dispose(){this.dispatchEvent({type:"dispose"})}set needsUpdate(t){t===!0&&this.version++}},hs=class extends ii{constructor(t){super(),this.isMeshBasicMaterial=!0,this.type="MeshBasicMaterial",this.color=new ie(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.combine=ih,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.color.copy(t.color),this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.specularMap=t.specularMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.combine=t.combine,this.reflectivity=t.reflectivity,this.refractionRatio=t.refractionRatio,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.fog=t.fog,this}};var Ce=new Y,dr=new bt,we=class{constructor(t,e,i=!1){if(Array.isArray(t))throw new TypeError("THREE.BufferAttribute: array should be a Typed Array.");this.isBufferAttribute=!0,this.name="",this.array=t,this.itemSize=e,this.count=t!==void 0?t.length/e:0,this.normalized=i,this.usage=nc,this._updateRange={offset:0,count:-1},this.updateRanges=[],this.gpuType=kn,this.version=0}onUploadCallback(){}set needsUpdate(t){t===!0&&this.version++}get updateRange(){return is("THREE.BufferAttribute: updateRange() is deprecated and will be removed in r169. Use addUpdateRange() instead."),this._updateRange}setUsage(t){return this.usage=t,this}addUpdateRange(t,e){this.updateRanges.push({start:t,count:e})}clearUpdateRanges(){this.updateRanges.length=0}copy(t){return this.name=t.name,this.array=new t.array.constructor(t.array),this.itemSize=t.itemSize,this.count=t.count,this.normalized=t.normalized,this.usage=t.usage,this.gpuType=t.gpuType,this}copyAt(t,e,i){t*=this.itemSize,i*=e.itemSize;for(let r=0,o=this.itemSize;r<o;r++)this.array[t+r]=e.array[i+r];return this}copyArray(t){return this.array.set(t),this}applyMatrix3(t){if(this.itemSize===2)for(let e=0,i=this.count;e<i;e++)dr.fromBufferAttribute(this,e),dr.applyMatrix3(t),this.setXY(e,dr.x,dr.y);else if(this.itemSize===3)for(let e=0,i=this.count;e<i;e++)Ce.fromBufferAttribute(this,e),Ce.applyMatrix3(t),this.setXYZ(e,Ce.x,Ce.y,Ce.z);return this}applyMatrix4(t){for(let e=0,i=this.count;e<i;e++)Ce.fromBufferAttribute(this,e),Ce.applyMatrix4(t),this.setXYZ(e,Ce.x,Ce.y,Ce.z);return this}applyNormalMatrix(t){for(let e=0,i=this.count;e<i;e++)Ce.fromBufferAttribute(this,e),Ce.applyNormalMatrix(t),this.setXYZ(e,Ce.x,Ce.y,Ce.z);return this}transformDirection(t){for(let e=0,i=this.count;e<i;e++)Ce.fromBufferAttribute(this,e),Ce.transformDirection(t),this.setXYZ(e,Ce.x,Ce.y,Ce.z);return this}set(t,e=0){return this.array.set(t,e),this}getComponent(t,e){let i=this.array[t*this.itemSize+e];return this.normalized&&(i=$i(i,this.array)),i}setComponent(t,e,i){return this.normalized&&(i=Ze(i,this.array)),this.array[t*this.itemSize+e]=i,this}getX(t){let e=this.array[t*this.itemSize];return this.normalized&&(e=$i(e,this.array)),e}setX(t,e){return this.normalized&&(e=Ze(e,this.array)),this.array[t*this.itemSize]=e,this}getY(t){let e=this.array[t*this.itemSize+1];return this.normalized&&(e=$i(e,this.array)),e}setY(t,e){return this.normalized&&(e=Ze(e,this.array)),this.array[t*this.itemSize+1]=e,this}getZ(t){let e=this.array[t*this.itemSize+2];return this.normalized&&(e=$i(e,this.array)),e}setZ(t,e){return this.normalized&&(e=Ze(e,this.array)),this.array[t*this.itemSize+2]=e,this}getW(t){let e=this.array[t*this.itemSize+3];return this.normalized&&(e=$i(e,this.array)),e}setW(t,e){return this.normalized&&(e=Ze(e,this.array)),this.array[t*this.itemSize+3]=e,this}setXY(t,e,i){return t*=this.itemSize,this.normalized&&(e=Ze(e,this.array),i=Ze(i,this.array)),this.array[t+0]=e,this.array[t+1]=i,this}setXYZ(t,e,i,r){return t*=this.itemSize,this.normalized&&(e=Ze(e,this.array),i=Ze(i,this.array),r=Ze(r,this.array)),this.array[t+0]=e,this.array[t+1]=i,this.array[t+2]=r,this}setXYZW(t,e,i,r,o){return t*=this.itemSize,this.normalized&&(e=Ze(e,this.array),i=Ze(i,this.array),r=Ze(r,this.array),o=Ze(o,this.array)),this.array[t+0]=e,this.array[t+1]=i,this.array[t+2]=r,this.array[t+3]=o,this}onUpload(t){return this.onUploadCallback=t,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){let t={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return this.name!==""&&(t.name=this.name),this.usage!==nc&&(t.usage=this.usage),t}};var Wr=class extends we{constructor(t,e,i){super(new Uint16Array(t),e,i)}};var Yr=class extends we{constructor(t,e,i){super(new Uint32Array(t),e,i)}};var Ne=class extends we{constructor(t,e,i){super(new Float32Array(t),e,i)}};var kf=0,hn=new ve,Zo=new Ye,Xi=new Y,on=new sn,Cs=new sn,Be=new Y,Ie=class n extends wn{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:kf++}),this.uuid=Ci(),this.name="",this.type="BufferGeometry",this.index=null,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={}}getIndex(){return this.index}setIndex(t){return Array.isArray(t)?this.index=new(_h(t)?Yr:Wr)(t,1):this.index=t,this}getAttribute(t){return this.attributes[t]}setAttribute(t,e){return this.attributes[t]=e,this}deleteAttribute(t){return delete this.attributes[t],this}hasAttribute(t){return this.attributes[t]!==void 0}addGroup(t,e,i=0){this.groups.push({start:t,count:e,materialIndex:i})}clearGroups(){this.groups=[]}setDrawRange(t,e){this.drawRange.start=t,this.drawRange.count=e}applyMatrix4(t){let e=this.attributes.position;e!==void 0&&(e.applyMatrix4(t),e.needsUpdate=!0);let i=this.attributes.normal;if(i!==void 0){let o=new ce().getNormalMatrix(t);i.applyNormalMatrix(o),i.needsUpdate=!0}let r=this.attributes.tangent;return r!==void 0&&(r.transformDirection(t),r.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this}applyQuaternion(t){return hn.makeRotationFromQuaternion(t),this.applyMatrix4(hn),this}rotateX(t){return hn.makeRotationX(t),this.applyMatrix4(hn),this}rotateY(t){return hn.makeRotationY(t),this.applyMatrix4(hn),this}rotateZ(t){return hn.makeRotationZ(t),this.applyMatrix4(hn),this}translate(t,e,i){return hn.makeTranslation(t,e,i),this.applyMatrix4(hn),this}scale(t,e,i){return hn.makeScale(t,e,i),this.applyMatrix4(hn),this}lookAt(t){return Zo.lookAt(t),Zo.updateMatrix(),this.applyMatrix4(Zo.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(Xi).negate(),this.translate(Xi.x,Xi.y,Xi.z),this}setFromPoints(t){let e=[];for(let i=0,r=t.length;i<r;i++){let o=t[i];e.push(o.x,o.y,o.z||0)}return this.setAttribute("position",new Ne(e,3)),this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new sn);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){console.error('THREE.BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box. Alternatively set "mesh.frustumCulled" to "false".',this),this.boundingBox.set(new Y(-1/0,-1/0,-1/0),new Y(1/0,1/0,1/0));return}if(t!==void 0){if(this.boundingBox.setFromBufferAttribute(t),e)for(let i=0,r=e.length;i<r;i++){let o=e[i];on.setFromBufferAttribute(o),this.morphTargetsRelative?(Be.addVectors(this.boundingBox.min,on.min),this.boundingBox.expandByPoint(Be),Be.addVectors(this.boundingBox.max,on.max),this.boundingBox.expandByPoint(Be)):(this.boundingBox.expandByPoint(on.min),this.boundingBox.expandByPoint(on.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&console.error('THREE.BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.',this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new ni);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){console.error('THREE.BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere. Alternatively set "mesh.frustumCulled" to "false".',this),this.boundingSphere.set(new Y,1/0);return}if(t){let i=this.boundingSphere.center;if(on.setFromBufferAttribute(t),e)for(let o=0,c=e.length;o<c;o++){let l=e[o];Cs.setFromBufferAttribute(l),this.morphTargetsRelative?(Be.addVectors(on.min,Cs.min),on.expandByPoint(Be),Be.addVectors(on.max,Cs.max),on.expandByPoint(Be)):(on.expandByPoint(Cs.min),on.expandByPoint(Cs.max))}on.getCenter(i);let r=0;for(let o=0,c=t.count;o<c;o++)Be.fromBufferAttribute(t,o),r=Math.max(r,i.distanceToSquared(Be));if(e)for(let o=0,c=e.length;o<c;o++){let l=e[o],u=this.morphTargetsRelative;for(let f=0,p=l.count;f<p;f++)Be.fromBufferAttribute(l,f),u&&(Xi.fromBufferAttribute(t,f),Be.add(Xi)),r=Math.max(r,i.distanceToSquared(Be))}this.boundingSphere.radius=Math.sqrt(r),isNaN(this.boundingSphere.radius)&&console.error('THREE.BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.',this)}}computeTangents(){let t=this.index,e=this.attributes;if(t===null||e.position===void 0||e.normal===void 0||e.uv===void 0){console.error("THREE.BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)");return}let i=t.array,r=e.position.array,o=e.normal.array,c=e.uv.array,l=r.length/3;this.hasAttribute("tangent")===!1&&this.setAttribute("tangent",new we(new Float32Array(4*l),4));let u=this.getAttribute("tangent").array,f=[],p=[];for(let E=0;E<l;E++)f[E]=new Y,p[E]=new Y;let m=new Y,_=new Y,v=new Y,M=new bt,T=new bt,y=new bt,x=new Y,L=new Y;function S(E,w,J){m.fromArray(r,E*3),_.fromArray(r,w*3),v.fromArray(r,J*3),M.fromArray(c,E*2),T.fromArray(c,w*2),y.fromArray(c,J*2),_.sub(m),v.sub(m),T.sub(M),y.sub(M);let j=1/(T.x*y.y-y.x*T.y);isFinite(j)&&(x.copy(_).multiplyScalar(y.y).addScaledVector(v,-T.y).multiplyScalar(j),L.copy(v).multiplyScalar(T.x).addScaledVector(_,-y.x).multiplyScalar(j),f[E].add(x),f[w].add(x),f[J].add(x),p[E].add(L),p[w].add(L),p[J].add(L))}let I=this.groups;I.length===0&&(I=[{start:0,count:i.length}]);for(let E=0,w=I.length;E<w;++E){let J=I[E],j=J.start,U=J.count;for(let O=j,q=j+U;O<q;O+=3)S(i[O+0],i[O+1],i[O+2])}let H=new Y,F=new Y,B=new Y,et=new Y;function ft(E){B.fromArray(o,E*3),et.copy(B);let w=f[E];H.copy(w),H.sub(B.multiplyScalar(B.dot(w))).normalize(),F.crossVectors(et,w);let j=F.dot(p[E])<0?-1:1;u[E*4]=H.x,u[E*4+1]=H.y,u[E*4+2]=H.z,u[E*4+3]=j}for(let E=0,w=I.length;E<w;++E){let J=I[E],j=J.start,U=J.count;for(let O=j,q=j+U;O<q;O+=3)ft(i[O+0]),ft(i[O+1]),ft(i[O+2])}}computeVertexNormals(){let t=this.index,e=this.getAttribute("position");if(e!==void 0){let i=this.getAttribute("normal");if(i===void 0)i=new we(new Float32Array(e.count*3),3),this.setAttribute("normal",i);else for(let _=0,v=i.count;_<v;_++)i.setXYZ(_,0,0,0);let r=new Y,o=new Y,c=new Y,l=new Y,u=new Y,f=new Y,p=new Y,m=new Y;if(t)for(let _=0,v=t.count;_<v;_+=3){let M=t.getX(_+0),T=t.getX(_+1),y=t.getX(_+2);r.fromBufferAttribute(e,M),o.fromBufferAttribute(e,T),c.fromBufferAttribute(e,y),p.subVectors(c,o),m.subVectors(r,o),p.cross(m),l.fromBufferAttribute(i,M),u.fromBufferAttribute(i,T),f.fromBufferAttribute(i,y),l.add(p),u.add(p),f.add(p),i.setXYZ(M,l.x,l.y,l.z),i.setXYZ(T,u.x,u.y,u.z),i.setXYZ(y,f.x,f.y,f.z)}else for(let _=0,v=e.count;_<v;_+=3)r.fromBufferAttribute(e,_+0),o.fromBufferAttribute(e,_+1),c.fromBufferAttribute(e,_+2),p.subVectors(c,o),m.subVectors(r,o),p.cross(m),i.setXYZ(_+0,p.x,p.y,p.z),i.setXYZ(_+1,p.x,p.y,p.z),i.setXYZ(_+2,p.x,p.y,p.z);this.normalizeNormals(),i.needsUpdate=!0}}normalizeNormals(){let t=this.attributes.normal;for(let e=0,i=t.count;e<i;e++)Be.fromBufferAttribute(t,e),Be.normalize(),t.setXYZ(e,Be.x,Be.y,Be.z)}toNonIndexed(){function t(l,u){let f=l.array,p=l.itemSize,m=l.normalized,_=new f.constructor(u.length*p),v=0,M=0;for(let T=0,y=u.length;T<y;T++){l.isInterleavedBufferAttribute?v=u[T]*l.data.stride+l.offset:v=u[T]*p;for(let x=0;x<p;x++)_[M++]=f[v++]}return new we(_,p,m)}if(this.index===null)return console.warn("THREE.BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed."),this;let e=new n,i=this.index.array,r=this.attributes;for(let l in r){let u=r[l],f=t(u,i);e.setAttribute(l,f)}let o=this.morphAttributes;for(let l in o){let u=[],f=o[l];for(let p=0,m=f.length;p<m;p++){let _=f[p],v=t(_,i);u.push(v)}e.morphAttributes[l]=u}e.morphTargetsRelative=this.morphTargetsRelative;let c=this.groups;for(let l=0,u=c.length;l<u;l++){let f=c[l];e.addGroup(f.start,f.count,f.materialIndex)}return e}toJSON(){let t={metadata:{version:4.6,type:"BufferGeometry",generator:"BufferGeometry.toJSON"}};if(t.uuid=this.uuid,t.type=this.type,this.name!==""&&(t.name=this.name),Object.keys(this.userData).length>0&&(t.userData=this.userData),this.parameters!==void 0){let u=this.parameters;for(let f in u)u[f]!==void 0&&(t[f]=u[f]);return t}t.data={attributes:{}};let e=this.index;e!==null&&(t.data.index={type:e.array.constructor.name,array:Array.prototype.slice.call(e.array)});let i=this.attributes;for(let u in i){let f=i[u];t.data.attributes[u]=f.toJSON(t.data)}let r={},o=!1;for(let u in this.morphAttributes){let f=this.morphAttributes[u],p=[];for(let m=0,_=f.length;m<_;m++){let v=f[m];p.push(v.toJSON(t.data))}p.length>0&&(r[u]=p,o=!0)}o&&(t.data.morphAttributes=r,t.data.morphTargetsRelative=this.morphTargetsRelative);let c=this.groups;c.length>0&&(t.data.groups=JSON.parse(JSON.stringify(c)));let l=this.boundingSphere;return l!==null&&(t.data.boundingSphere={center:l.center.toArray(),radius:l.radius}),t}clone(){return new this.constructor().copy(this)}copy(t){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;let e={};this.name=t.name;let i=t.index;i!==null&&this.setIndex(i.clone(e));let r=t.attributes;for(let f in r){let p=r[f];this.setAttribute(f,p.clone(e))}let o=t.morphAttributes;for(let f in o){let p=[],m=o[f];for(let _=0,v=m.length;_<v;_++)p.push(m[_].clone(e));this.morphAttributes[f]=p}this.morphTargetsRelative=t.morphTargetsRelative;let c=t.groups;for(let f=0,p=c.length;f<p;f++){let m=c[f];this.addGroup(m.start,m.count,m.materialIndex)}let l=t.boundingBox;l!==null&&(this.boundingBox=l.clone());let u=t.boundingSphere;return u!==null&&(this.boundingSphere=u.clone()),this.drawRange.start=t.drawRange.start,this.drawRange.count=t.drawRange.count,this.userData=t.userData,this}dispose(){this.dispatchEvent({type:"dispose"})}},gc=new ve,hi=new vi,pr=new ni,_c=new Y,Wi=new Y,Yi=new Y,qi=new Y,Jo=new Y,mr=new Y,gr=new bt,_r=new bt,yr=new bt,yc=new Y,xc=new Y,vc=new Y,xr=new Y,vr=new Y,Ae=class extends Ye{constructor(t=new Ie,e=new hs){super(),this.isMesh=!0,this.type="Mesh",this.geometry=t,this.material=e,this.updateMorphTargets()}copy(t,e){return super.copy(t,e),t.morphTargetInfluences!==void 0&&(this.morphTargetInfluences=t.morphTargetInfluences.slice()),t.morphTargetDictionary!==void 0&&(this.morphTargetDictionary=Object.assign({},t.morphTargetDictionary)),this.material=Array.isArray(t.material)?t.material.slice():t.material,this.geometry=t.geometry,this}updateMorphTargets(){let e=this.geometry.morphAttributes,i=Object.keys(e);if(i.length>0){let r=e[i[0]];if(r!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let o=0,c=r.length;o<c;o++){let l=r[o].name||String(o);this.morphTargetInfluences.push(0),this.morphTargetDictionary[l]=o}}}}getVertexPosition(t,e){let i=this.geometry,r=i.attributes.position,o=i.morphAttributes.position,c=i.morphTargetsRelative;e.fromBufferAttribute(r,t);let l=this.morphTargetInfluences;if(o&&l){mr.set(0,0,0);for(let u=0,f=o.length;u<f;u++){let p=l[u],m=o[u];p!==0&&(Jo.fromBufferAttribute(m,t),c?mr.addScaledVector(Jo,p):mr.addScaledVector(Jo.sub(e),p))}e.add(mr)}return e}raycast(t,e){let i=this.geometry,r=this.material,o=this.matrixWorld;r!==void 0&&(i.boundingSphere===null&&i.computeBoundingSphere(),pr.copy(i.boundingSphere),pr.applyMatrix4(o),hi.copy(t.ray).recast(t.near),!(pr.containsPoint(hi.origin)===!1&&(hi.intersectSphere(pr,_c)===null||hi.origin.distanceToSquared(_c)>(t.far-t.near)**2))&&(gc.copy(o).invert(),hi.copy(t.ray).applyMatrix4(gc),!(i.boundingBox!==null&&hi.intersectsBox(i.boundingBox)===!1)&&this._computeIntersections(t,e,hi)))}_computeIntersections(t,e,i){let r,o=this.geometry,c=this.material,l=o.index,u=o.attributes.position,f=o.attributes.uv,p=o.attributes.uv1,m=o.attributes.normal,_=o.groups,v=o.drawRange;if(l!==null)if(Array.isArray(c))for(let M=0,T=_.length;M<T;M++){let y=_[M],x=c[y.materialIndex],L=Math.max(y.start,v.start),S=Math.min(l.count,Math.min(y.start+y.count,v.start+v.count));for(let I=L,H=S;I<H;I+=3){let F=l.getX(I),B=l.getX(I+1),et=l.getX(I+2);r=Mr(this,x,t,i,f,p,m,F,B,et),r&&(r.faceIndex=Math.floor(I/3),r.face.materialIndex=y.materialIndex,e.push(r))}}else{let M=Math.max(0,v.start),T=Math.min(l.count,v.start+v.count);for(let y=M,x=T;y<x;y+=3){let L=l.getX(y),S=l.getX(y+1),I=l.getX(y+2);r=Mr(this,c,t,i,f,p,m,L,S,I),r&&(r.faceIndex=Math.floor(y/3),e.push(r))}}else if(u!==void 0)if(Array.isArray(c))for(let M=0,T=_.length;M<T;M++){let y=_[M],x=c[y.materialIndex],L=Math.max(y.start,v.start),S=Math.min(u.count,Math.min(y.start+y.count,v.start+v.count));for(let I=L,H=S;I<H;I+=3){let F=I,B=I+1,et=I+2;r=Mr(this,x,t,i,f,p,m,F,B,et),r&&(r.faceIndex=Math.floor(I/3),r.face.materialIndex=y.materialIndex,e.push(r))}}else{let M=Math.max(0,v.start),T=Math.min(u.count,v.start+v.count);for(let y=M,x=T;y<x;y+=3){let L=y,S=y+1,I=y+2;r=Mr(this,c,t,i,f,p,m,L,S,I),r&&(r.faceIndex=Math.floor(y/3),e.push(r))}}}};function Vf(n,t,e,i,r,o,c,l){let u;if(t.side===nn?u=i.intersectTriangle(c,o,r,!0,l):u=i.intersectTriangle(r,o,c,t.side===ei,l),u===null)return null;vr.copy(l),vr.applyMatrix4(n.matrixWorld);let f=e.ray.origin.distanceTo(vr);return f<e.near||f>e.far?null:{distance:f,point:vr.clone(),object:n}}function Mr(n,t,e,i,r,o,c,l,u,f){n.getVertexPosition(l,Wi),n.getVertexPosition(u,Yi),n.getVertexPosition(f,qi);let p=Vf(n,t,e,i,Wi,Yi,qi,xr);if(p){r&&(gr.fromBufferAttribute(r,l),_r.fromBufferAttribute(r,u),yr.fromBufferAttribute(r,f),p.uv=gi.getInterpolation(xr,Wi,Yi,qi,gr,_r,yr,new bt)),o&&(gr.fromBufferAttribute(o,l),_r.fromBufferAttribute(o,u),yr.fromBufferAttribute(o,f),p.uv1=gi.getInterpolation(xr,Wi,Yi,qi,gr,_r,yr,new bt),p.uv2=p.uv1),c&&(yc.fromBufferAttribute(c,l),xc.fromBufferAttribute(c,u),vc.fromBufferAttribute(c,f),p.normal=gi.getInterpolation(xr,Wi,Yi,qi,yc,xc,vc,new Y),p.normal.dot(i.direction)>0&&p.normal.multiplyScalar(-1));let m={a:l,b:u,c:f,normal:new Y,materialIndex:0};gi.getNormal(Wi,Yi,qi,m.normal),p.face=m}return p}var Bs=class n extends Ie{constructor(t=1,e=1,i=1,r=1,o=1,c=1){super(),this.type="BoxGeometry",this.parameters={width:t,height:e,depth:i,widthSegments:r,heightSegments:o,depthSegments:c};let l=this;r=Math.floor(r),o=Math.floor(o),c=Math.floor(c);let u=[],f=[],p=[],m=[],_=0,v=0;M("z","y","x",-1,-1,i,e,t,c,o,0),M("z","y","x",1,-1,i,e,-t,c,o,1),M("x","z","y",1,1,t,i,e,r,c,2),M("x","z","y",1,-1,t,i,-e,r,c,3),M("x","y","z",1,-1,t,e,i,r,o,4),M("x","y","z",-1,-1,t,e,-i,r,o,5),this.setIndex(u),this.setAttribute("position",new Ne(f,3)),this.setAttribute("normal",new Ne(p,3)),this.setAttribute("uv",new Ne(m,2));function M(T,y,x,L,S,I,H,F,B,et,ft){let E=I/B,w=H/et,J=I/2,j=H/2,U=F/2,O=B+1,q=et+1,N=0,P=0,W=new Y;for(let Z=0;Z<q;Z++){let K=Z*w-j;for(let $=0;$<O;$++){let Tt=$*E-J;W[T]=Tt*L,W[y]=K*S,W[x]=U,f.push(W.x,W.y,W.z),W[T]=0,W[y]=0,W[x]=F>0?1:-1,p.push(W.x,W.y,W.z),m.push($/B),m.push(1-Z/et),N+=1}}for(let Z=0;Z<et;Z++)for(let K=0;K<B;K++){let $=_+K+O*Z,Tt=_+K+O*(Z+1),nt=_+(K+1)+O*(Z+1),dt=_+(K+1)+O*Z;u.push($,Tt,dt),u.push(Tt,nt,dt),P+=6}l.addGroup(v,P,ft),v+=P,_+=N}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new n(t.width,t.height,t.depth,t.widthSegments,t.heightSegments,t.depthSegments)}};function us(n){let t={};for(let e in n){t[e]={};for(let i in n[e]){let r=n[e][i];r&&(r.isColor||r.isMatrix3||r.isMatrix4||r.isVector2||r.isVector3||r.isVector4||r.isTexture||r.isQuaternion)?r.isRenderTargetTexture?(console.warn("UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms()."),t[e][i]=null):t[e][i]=r.clone():Array.isArray(r)?t[e][i]=r.slice():t[e][i]=r}}return t}function Je(n){let t={};for(let e=0;e<n.length;e++){let i=us(n[e]);for(let r in i)t[r]=i[r]}return t}function Hf(n){let t=[];for(let e=0;e<n.length;e++)t.push(n[e].clone());return t}function xh(n){return n.getRenderTarget()===null?n.outputColorSpace:me.workingColorSpace}var Gf={clone:us,merge:Je},Xf=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,Wf=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`,An=class extends ii{constructor(t){super(),this.isShaderMaterial=!0,this.type="ShaderMaterial",this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=Xf,this.fragmentShader=Wf,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={derivatives:!1,fragDepth:!1,drawBuffers:!1,shaderTextureLOD:!1,clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,t!==void 0&&this.setValues(t)}copy(t){return super.copy(t),this.fragmentShader=t.fragmentShader,this.vertexShader=t.vertexShader,this.uniforms=us(t.uniforms),this.uniformsGroups=Hf(t.uniformsGroups),this.defines=Object.assign({},t.defines),this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.fog=t.fog,this.lights=t.lights,this.clipping=t.clipping,this.extensions=Object.assign({},t.extensions),this.glslVersion=t.glslVersion,this}toJSON(t){let e=super.toJSON(t);e.glslVersion=this.glslVersion,e.uniforms={};for(let r in this.uniforms){let c=this.uniforms[r].value;c&&c.isTexture?e.uniforms[r]={type:"t",value:c.toJSON(t).uuid}:c&&c.isColor?e.uniforms[r]={type:"c",value:c.getHex()}:c&&c.isVector2?e.uniforms[r]={type:"v2",value:c.toArray()}:c&&c.isVector3?e.uniforms[r]={type:"v3",value:c.toArray()}:c&&c.isVector4?e.uniforms[r]={type:"v4",value:c.toArray()}:c&&c.isMatrix3?e.uniforms[r]={type:"m3",value:c.toArray()}:c&&c.isMatrix4?e.uniforms[r]={type:"m4",value:c.toArray()}:e.uniforms[r]={value:c}}Object.keys(this.defines).length>0&&(e.defines=this.defines),e.vertexShader=this.vertexShader,e.fragmentShader=this.fragmentShader,e.lights=this.lights,e.clipping=this.clipping;let i={};for(let r in this.extensions)this.extensions[r]===!0&&(i[r]=!0);return Object.keys(i).length>0&&(e.extensions=i),e}},qr=class extends Ye{constructor(){super(),this.isCamera=!0,this.type="Camera",this.matrixWorldInverse=new ve,this.projectionMatrix=new ve,this.projectionMatrixInverse=new ve,this.coordinateSystem=Vn}copy(t,e){return super.copy(t,e),this.matrixWorldInverse.copy(t.matrixWorldInverse),this.projectionMatrix.copy(t.projectionMatrix),this.projectionMatrixInverse.copy(t.projectionMatrixInverse),this.coordinateSystem=t.coordinateSystem,this}getWorldDirection(t){return super.getWorldDirection(t).negate()}updateMatrixWorld(t){super.updateMatrixWorld(t),this.matrixWorldInverse.copy(this.matrixWorld).invert()}updateWorldMatrix(t,e){super.updateWorldMatrix(t,e),this.matrixWorldInverse.copy(this.matrixWorld).invert()}clone(){return new this.constructor().copy(this)}},Kn=new Y,Mc=new bt,Sc=new bt,$e=class extends qr{constructor(t=50,e=1,i=.1,r=2e3){super(),this.isPerspectiveCamera=!0,this.type="PerspectiveCamera",this.fov=t,this.zoom=1,this.near=i,this.far=r,this.focus=10,this.aspect=e,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.fov=t.fov,this.zoom=t.zoom,this.near=t.near,this.far=t.far,this.focus=t.focus,this.aspect=t.aspect,this.view=t.view===null?null:Object.assign({},t.view),this.filmGauge=t.filmGauge,this.filmOffset=t.filmOffset,this}setFocalLength(t){let e=.5*this.getFilmHeight()/t;this.fov=Us*2*Math.atan(e),this.updateProjectionMatrix()}getFocalLength(){let t=Math.tan(ns*.5*this.fov);return .5*this.getFilmHeight()/t}getEffectiveFOV(){return Us*2*Math.atan(Math.tan(ns*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(t,e,i){Kn.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),e.set(Kn.x,Kn.y).multiplyScalar(-t/Kn.z),Kn.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),i.set(Kn.x,Kn.y).multiplyScalar(-t/Kn.z)}getViewSize(t,e){return this.getViewBounds(t,Mc,Sc),e.subVectors(Sc,Mc)}setViewOffset(t,e,i,r,o,c){this.aspect=t/e,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=i,this.view.offsetY=r,this.view.width=o,this.view.height=c,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=this.near,e=t*Math.tan(ns*.5*this.fov)/this.zoom,i=2*e,r=this.aspect*i,o=-.5*r,c=this.view;if(this.view!==null&&this.view.enabled){let u=c.fullWidth,f=c.fullHeight;o+=c.offsetX*r/u,e-=c.offsetY*i/f,r*=c.width/u,i*=c.height/f}let l=this.filmOffset;l!==0&&(o+=t*l/this.getFilmWidth()),this.projectionMatrix.makePerspective(o,o+r,e,e-i,t,this.far,this.coordinateSystem),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.fov=this.fov,e.object.zoom=this.zoom,e.object.near=this.near,e.object.far=this.far,e.object.focus=this.focus,e.object.aspect=this.aspect,this.view!==null&&(e.object.view=Object.assign({},this.view)),e.object.filmGauge=this.filmGauge,e.object.filmOffset=this.filmOffset,e}},Zi=-90,Ji=1,ya=class extends Ye{constructor(t,e,i){super(),this.type="CubeCamera",this.renderTarget=i,this.coordinateSystem=null,this.activeMipmapLevel=0;let r=new $e(Zi,Ji,t,e);r.layers=this.layers,this.add(r);let o=new $e(Zi,Ji,t,e);o.layers=this.layers,this.add(o);let c=new $e(Zi,Ji,t,e);c.layers=this.layers,this.add(c);let l=new $e(Zi,Ji,t,e);l.layers=this.layers,this.add(l);let u=new $e(Zi,Ji,t,e);u.layers=this.layers,this.add(u);let f=new $e(Zi,Ji,t,e);f.layers=this.layers,this.add(f)}updateCoordinateSystem(){let t=this.coordinateSystem,e=this.children.concat(),[i,r,o,c,l,u]=e;for(let f of e)this.remove(f);if(t===Vn)i.up.set(0,1,0),i.lookAt(1,0,0),r.up.set(0,1,0),r.lookAt(-1,0,0),o.up.set(0,0,-1),o.lookAt(0,1,0),c.up.set(0,0,1),c.lookAt(0,-1,0),l.up.set(0,1,0),l.lookAt(0,0,1),u.up.set(0,1,0),u.lookAt(0,0,-1);else if(t===zr)i.up.set(0,-1,0),i.lookAt(-1,0,0),r.up.set(0,-1,0),r.lookAt(1,0,0),o.up.set(0,0,1),o.lookAt(0,1,0),c.up.set(0,0,-1),c.lookAt(0,-1,0),l.up.set(0,-1,0),l.lookAt(0,0,1),u.up.set(0,-1,0),u.lookAt(0,0,-1);else throw new Error("THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: "+t);for(let f of e)this.add(f),f.updateMatrixWorld()}update(t,e){this.parent===null&&this.updateMatrixWorld();let{renderTarget:i,activeMipmapLevel:r}=this;this.coordinateSystem!==t.coordinateSystem&&(this.coordinateSystem=t.coordinateSystem,this.updateCoordinateSystem());let[o,c,l,u,f,p]=this.children,m=t.getRenderTarget(),_=t.getActiveCubeFace(),v=t.getActiveMipmapLevel(),M=t.xr.enabled;t.xr.enabled=!1;let T=i.texture.generateMipmaps;i.texture.generateMipmaps=!1,t.setRenderTarget(i,0,r),t.render(e,o),t.setRenderTarget(i,1,r),t.render(e,c),t.setRenderTarget(i,2,r),t.render(e,l),t.setRenderTarget(i,3,r),t.render(e,u),t.setRenderTarget(i,4,r),t.render(e,f),i.texture.generateMipmaps=T,t.setRenderTarget(i,5,r),t.render(e,p),t.setRenderTarget(m,_,v),t.xr.enabled=M,i.texture.needsPMREMUpdate=!0}},Zr=class extends fn{constructor(t,e,i,r,o,c,l,u,f,p){t=t!==void 0?t:[],e=e!==void 0?e:os,super(t,e,i,r,o,c,l,u,f,p),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(t){this.image=t}},xa=class extends Gn{constructor(t=1,e={}){super(t,t,e),this.isWebGLCubeRenderTarget=!0;let i={width:t,height:t,depth:1},r=[i,i,i,i,i,i];e.encoding!==void 0&&(is("THREE.WebGLCubeRenderTarget: option.encoding has been replaced by option.colorSpace."),e.colorSpace=e.encoding===xi?De:un),this.texture=new Zr(r,e.mapping,e.wrapS,e.wrapT,e.magFilter,e.minFilter,e.format,e.type,e.anisotropy,e.colorSpace),this.texture.isRenderTargetTexture=!0,this.texture.generateMipmaps=e.generateMipmaps!==void 0?e.generateMipmaps:!1,this.texture.minFilter=e.minFilter!==void 0?e.minFilter:en}fromEquirectangularTexture(t,e){this.texture.type=e.type,this.texture.colorSpace=e.colorSpace,this.texture.generateMipmaps=e.generateMipmaps,this.texture.minFilter=e.minFilter,this.texture.magFilter=e.magFilter;let i={uniforms:{tEquirect:{value:null}},vertexShader:`

				varying vec3 vWorldDirection;

				vec3 transformDirection( in vec3 dir, in mat4 matrix ) {

					return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );

				}

				void main() {

					vWorldDirection = transformDirection( position, modelMatrix );

					#include <begin_vertex>
					#include <project_vertex>

				}
			`,fragmentShader:`

				uniform sampler2D tEquirect;

				varying vec3 vWorldDirection;

				#include <common>

				void main() {

					vec3 direction = normalize( vWorldDirection );

					vec2 sampleUV = equirectUv( direction );

					gl_FragColor = texture2D( tEquirect, sampleUV );

				}
			`},r=new Bs(5,5,5),o=new An({name:"CubemapFromEquirect",uniforms:us(i.uniforms),vertexShader:i.vertexShader,fragmentShader:i.fragmentShader,side:nn,blending:jn});o.uniforms.tEquirect.value=e;let c=new Ae(r,o),l=e.minFilter;return e.minFilter===mi&&(e.minFilter=en),new ya(1,10,this).update(t,c),e.minFilter=l,c.geometry.dispose(),c.material.dispose(),this}clear(t,e,i,r){let o=t.getRenderTarget();for(let c=0;c<6;c++)t.setRenderTarget(this,c),t.clear(e,i,r);t.setRenderTarget(o)}},Ko=new Y,Yf=new Y,qf=new ce,an=class{constructor(t=new Y(1,0,0),e=0){this.isPlane=!0,this.normal=t,this.constant=e}set(t,e){return this.normal.copy(t),this.constant=e,this}setComponents(t,e,i,r){return this.normal.set(t,e,i),this.constant=r,this}setFromNormalAndCoplanarPoint(t,e){return this.normal.copy(t),this.constant=-e.dot(this.normal),this}setFromCoplanarPoints(t,e,i){let r=Ko.subVectors(i,e).cross(Yf.subVectors(t,e)).normalize();return this.setFromNormalAndCoplanarPoint(r,t),this}copy(t){return this.normal.copy(t.normal),this.constant=t.constant,this}normalize(){let t=1/this.normal.length();return this.normal.multiplyScalar(t),this.constant*=t,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(t){return this.normal.dot(t)+this.constant}distanceToSphere(t){return this.distanceToPoint(t.center)-t.radius}projectPoint(t,e){return e.copy(t).addScaledVector(this.normal,-this.distanceToPoint(t))}intersectLine(t,e){let i=t.delta(Ko),r=this.normal.dot(i);if(r===0)return this.distanceToPoint(t.start)===0?e.copy(t.start):null;let o=-(t.start.dot(this.normal)+this.constant)/r;return o<0||o>1?null:e.copy(t.start).addScaledVector(i,o)}intersectsLine(t){let e=this.distanceToPoint(t.start),i=this.distanceToPoint(t.end);return e<0&&i>0||i<0&&e>0}intersectsBox(t){return t.intersectsPlane(this)}intersectsSphere(t){return t.intersectsPlane(this)}coplanarPoint(t){return t.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(t,e){let i=e||qf.getNormalMatrix(t),r=this.coplanarPoint(Ko).applyMatrix4(t),o=this.normal.applyMatrix3(i).normalize();return this.constant=-r.dot(o),this}translate(t){return this.constant-=t.dot(this.normal),this}equals(t){return t.normal.equals(this.normal)&&t.constant===this.constant}clone(){return new this.constructor().copy(this)}},ui=new ni,Sr=new Y,zs=class{constructor(t=new an,e=new an,i=new an,r=new an,o=new an,c=new an){this.planes=[t,e,i,r,o,c]}set(t,e,i,r,o,c){let l=this.planes;return l[0].copy(t),l[1].copy(e),l[2].copy(i),l[3].copy(r),l[4].copy(o),l[5].copy(c),this}copy(t){let e=this.planes;for(let i=0;i<6;i++)e[i].copy(t.planes[i]);return this}setFromProjectionMatrix(t,e=Vn){let i=this.planes,r=t.elements,o=r[0],c=r[1],l=r[2],u=r[3],f=r[4],p=r[5],m=r[6],_=r[7],v=r[8],M=r[9],T=r[10],y=r[11],x=r[12],L=r[13],S=r[14],I=r[15];if(i[0].setComponents(u-o,_-f,y-v,I-x).normalize(),i[1].setComponents(u+o,_+f,y+v,I+x).normalize(),i[2].setComponents(u+c,_+p,y+M,I+L).normalize(),i[3].setComponents(u-c,_-p,y-M,I-L).normalize(),i[4].setComponents(u-l,_-m,y-T,I-S).normalize(),e===Vn)i[5].setComponents(u+l,_+m,y+T,I+S).normalize();else if(e===zr)i[5].setComponents(l,m,T,S).normalize();else throw new Error("THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: "+e);return this}intersectsObject(t){if(t.boundingSphere!==void 0)t.boundingSphere===null&&t.computeBoundingSphere(),ui.copy(t.boundingSphere).applyMatrix4(t.matrixWorld);else{let e=t.geometry;e.boundingSphere===null&&e.computeBoundingSphere(),ui.copy(e.boundingSphere).applyMatrix4(t.matrixWorld)}return this.intersectsSphere(ui)}intersectsSprite(t){return ui.center.set(0,0,0),ui.radius=.7071067811865476,ui.applyMatrix4(t.matrixWorld),this.intersectsSphere(ui)}intersectsSphere(t){let e=this.planes,i=t.center,r=-t.radius;for(let o=0;o<6;o++)if(e[o].distanceToPoint(i)<r)return!1;return!0}intersectsBox(t){let e=this.planes;for(let i=0;i<6;i++){let r=e[i];if(Sr.x=r.normal.x>0?t.max.x:t.min.x,Sr.y=r.normal.y>0?t.max.y:t.min.y,Sr.z=r.normal.z>0?t.max.z:t.min.z,r.distanceToPoint(Sr)<0)return!1}return!0}containsPoint(t){let e=this.planes;for(let i=0;i<6;i++)if(e[i].distanceToPoint(t)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}};function vh(){let n=null,t=!1,e=null,i=null;function r(o,c){e(o,c),i=n.requestAnimationFrame(r)}return{start:function(){t!==!0&&e!==null&&(i=n.requestAnimationFrame(r),t=!0)},stop:function(){n.cancelAnimationFrame(i),t=!1},setAnimationLoop:function(o){e=o},setContext:function(o){n=o}}}function Zf(n,t){let e=t.isWebGL2,i=new WeakMap;function r(f,p){let m=f.array,_=f.usage,v=m.byteLength,M=n.createBuffer();n.bindBuffer(p,M),n.bufferData(p,m,_),f.onUploadCallback();let T;if(m instanceof Float32Array)T=n.FLOAT;else if(m instanceof Uint16Array)if(f.isFloat16BufferAttribute)if(e)T=n.HALF_FLOAT;else throw new Error("THREE.WebGLAttributes: Usage of Float16BufferAttribute requires WebGL2.");else T=n.UNSIGNED_SHORT;else if(m instanceof Int16Array)T=n.SHORT;else if(m instanceof Uint32Array)T=n.UNSIGNED_INT;else if(m instanceof Int32Array)T=n.INT;else if(m instanceof Int8Array)T=n.BYTE;else if(m instanceof Uint8Array)T=n.UNSIGNED_BYTE;else if(m instanceof Uint8ClampedArray)T=n.UNSIGNED_BYTE;else throw new Error("THREE.WebGLAttributes: Unsupported buffer data format: "+m);return{buffer:M,type:T,bytesPerElement:m.BYTES_PER_ELEMENT,version:f.version,size:v}}function o(f,p,m){let _=p.array,v=p._updateRange,M=p.updateRanges;if(n.bindBuffer(m,f),v.count===-1&&M.length===0&&n.bufferSubData(m,0,_),M.length!==0){for(let T=0,y=M.length;T<y;T++){let x=M[T];e?n.bufferSubData(m,x.start*_.BYTES_PER_ELEMENT,_,x.start,x.count):n.bufferSubData(m,x.start*_.BYTES_PER_ELEMENT,_.subarray(x.start,x.start+x.count))}p.clearUpdateRanges()}v.count!==-1&&(e?n.bufferSubData(m,v.offset*_.BYTES_PER_ELEMENT,_,v.offset,v.count):n.bufferSubData(m,v.offset*_.BYTES_PER_ELEMENT,_.subarray(v.offset,v.offset+v.count)),v.count=-1),p.onUploadCallback()}function c(f){return f.isInterleavedBufferAttribute&&(f=f.data),i.get(f)}function l(f){f.isInterleavedBufferAttribute&&(f=f.data);let p=i.get(f);p&&(n.deleteBuffer(p.buffer),i.delete(f))}function u(f,p){if(f.isGLBufferAttribute){let _=i.get(f);(!_||_.version<f.version)&&i.set(f,{buffer:f.buffer,type:f.type,bytesPerElement:f.elementSize,version:f.version});return}f.isInterleavedBufferAttribute&&(f=f.data);let m=i.get(f);if(m===void 0)i.set(f,r(f,p));else if(m.version<f.version){if(m.size!==f.array.byteLength)throw new Error("THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.");o(m.buffer,f,p),m.version=f.version}}return{get:c,remove:l,update:u}}var Jr=class n extends Ie{constructor(t=1,e=1,i=1,r=1){super(),this.type="PlaneGeometry",this.parameters={width:t,height:e,widthSegments:i,heightSegments:r};let o=t/2,c=e/2,l=Math.floor(i),u=Math.floor(r),f=l+1,p=u+1,m=t/l,_=e/u,v=[],M=[],T=[],y=[];for(let x=0;x<p;x++){let L=x*_-c;for(let S=0;S<f;S++){let I=S*m-o;M.push(I,-L,0),T.push(0,0,1),y.push(S/l),y.push(1-x/u)}}for(let x=0;x<u;x++)for(let L=0;L<l;L++){let S=L+f*x,I=L+f*(x+1),H=L+1+f*(x+1),F=L+1+f*x;v.push(S,I,F),v.push(I,H,F)}this.setIndex(v),this.setAttribute("position",new Ne(M,3)),this.setAttribute("normal",new Ne(T,3)),this.setAttribute("uv",new Ne(y,2))}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new n(t.width,t.height,t.widthSegments,t.heightSegments)}},Jf=`#ifdef USE_ALPHAHASH
	if ( diffuseColor.a < getAlphaHashThreshold( vPosition ) ) discard;
#endif`,Kf=`#ifdef USE_ALPHAHASH
	const float ALPHA_HASH_SCALE = 0.05;
	float hash2D( vec2 value ) {
		return fract( 1.0e4 * sin( 17.0 * value.x + 0.1 * value.y ) * ( 0.1 + abs( sin( 13.0 * value.y + value.x ) ) ) );
	}
	float hash3D( vec3 value ) {
		return hash2D( vec2( hash2D( value.xy ), value.z ) );
	}
	float getAlphaHashThreshold( vec3 position ) {
		float maxDeriv = max(
			length( dFdx( position.xyz ) ),
			length( dFdy( position.xyz ) )
		);
		float pixScale = 1.0 / ( ALPHA_HASH_SCALE * maxDeriv );
		vec2 pixScales = vec2(
			exp2( floor( log2( pixScale ) ) ),
			exp2( ceil( log2( pixScale ) ) )
		);
		vec2 alpha = vec2(
			hash3D( floor( pixScales.x * position.xyz ) ),
			hash3D( floor( pixScales.y * position.xyz ) )
		);
		float lerpFactor = fract( log2( pixScale ) );
		float x = ( 1.0 - lerpFactor ) * alpha.x + lerpFactor * alpha.y;
		float a = min( lerpFactor, 1.0 - lerpFactor );
		vec3 cases = vec3(
			x * x / ( 2.0 * a * ( 1.0 - a ) ),
			( x - 0.5 * a ) / ( 1.0 - a ),
			1.0 - ( ( 1.0 - x ) * ( 1.0 - x ) / ( 2.0 * a * ( 1.0 - a ) ) )
		);
		float threshold = ( x < ( 1.0 - a ) )
			? ( ( x < a ) ? cases.x : cases.y )
			: cases.z;
		return clamp( threshold , 1.0e-6, 1.0 );
	}
#endif`,$f=`#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).g;
#endif`,jf=`#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,Qf=`#ifdef USE_ALPHATEST
	#ifdef ALPHA_TO_COVERAGE
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`,td=`#ifdef USE_ALPHATEST
	uniform float alphaTest;
#endif`,ed=`#ifdef USE_AOMAP
	float ambientOcclusion = ( texture2D( aoMap, vAoMapUv ).r - 1.0 ) * aoMapIntensity + 1.0;
	reflectedLight.indirectDiffuse *= ambientOcclusion;
	#if defined( USE_CLEARCOAT ) 
		clearcoatSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_SHEEN ) 
		sheenSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD )
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		reflectedLight.indirectSpecular *= computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness );
	#endif
#endif`,nd=`#ifdef USE_AOMAP
	uniform sampler2D aoMap;
	uniform float aoMapIntensity;
#endif`,id=`#ifdef USE_BATCHING
	attribute float batchId;
	uniform highp sampler2D batchingTexture;
	mat4 getBatchingMatrix( const in float i ) {
		int size = textureSize( batchingTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( batchingTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( batchingTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( batchingTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( batchingTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
#endif`,sd=`#ifdef USE_BATCHING
	mat4 batchingMatrix = getBatchingMatrix( batchId );
#endif`,rd=`vec3 transformed = vec3( position );
#ifdef USE_ALPHAHASH
	vPosition = vec3( position );
#endif`,od=`vec3 objectNormal = vec3( normal );
#ifdef USE_TANGENT
	vec3 objectTangent = vec3( tangent.xyz );
#endif`,ad=`float G_BlinnPhong_Implicit( ) {
	return 0.25;
}
float D_BlinnPhong( const in float shininess, const in float dotNH ) {
	return RECIPROCAL_PI * ( shininess * 0.5 + 1.0 ) * pow( dotNH, shininess );
}
vec3 BRDF_BlinnPhong( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in vec3 specularColor, const in float shininess ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( specularColor, 1.0, dotVH );
	float G = G_BlinnPhong_Implicit( );
	float D = D_BlinnPhong( shininess, dotNH );
	return F * ( G * D );
} // validated`,ld=`#ifdef USE_IRIDESCENCE
	const mat3 XYZ_TO_REC709 = mat3(
		 3.2404542, -0.9692660,  0.0556434,
		-1.5371385,  1.8760108, -0.2040259,
		-0.4985314,  0.0415560,  1.0572252
	);
	vec3 Fresnel0ToIor( vec3 fresnel0 ) {
		vec3 sqrtF0 = sqrt( fresnel0 );
		return ( vec3( 1.0 ) + sqrtF0 ) / ( vec3( 1.0 ) - sqrtF0 );
	}
	vec3 IorToFresnel0( vec3 transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - vec3( incidentIor ) ) / ( transmittedIor + vec3( incidentIor ) ) );
	}
	float IorToFresnel0( float transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - incidentIor ) / ( transmittedIor + incidentIor ));
	}
	vec3 evalSensitivity( float OPD, vec3 shift ) {
		float phase = 2.0 * PI * OPD * 1.0e-9;
		vec3 val = vec3( 5.4856e-13, 4.4201e-13, 5.2481e-13 );
		vec3 pos = vec3( 1.6810e+06, 1.7953e+06, 2.2084e+06 );
		vec3 var = vec3( 4.3278e+09, 9.3046e+09, 6.6121e+09 );
		vec3 xyz = val * sqrt( 2.0 * PI * var ) * cos( pos * phase + shift ) * exp( - pow2( phase ) * var );
		xyz.x += 9.7470e-14 * sqrt( 2.0 * PI * 4.5282e+09 ) * cos( 2.2399e+06 * phase + shift[ 0 ] ) * exp( - 4.5282e+09 * pow2( phase ) );
		xyz /= 1.0685e-7;
		vec3 rgb = XYZ_TO_REC709 * xyz;
		return rgb;
	}
	vec3 evalIridescence( float outsideIOR, float eta2, float cosTheta1, float thinFilmThickness, vec3 baseF0 ) {
		vec3 I;
		float iridescenceIOR = mix( outsideIOR, eta2, smoothstep( 0.0, 0.03, thinFilmThickness ) );
		float sinTheta2Sq = pow2( outsideIOR / iridescenceIOR ) * ( 1.0 - pow2( cosTheta1 ) );
		float cosTheta2Sq = 1.0 - sinTheta2Sq;
		if ( cosTheta2Sq < 0.0 ) {
			return vec3( 1.0 );
		}
		float cosTheta2 = sqrt( cosTheta2Sq );
		float R0 = IorToFresnel0( iridescenceIOR, outsideIOR );
		float R12 = F_Schlick( R0, 1.0, cosTheta1 );
		float T121 = 1.0 - R12;
		float phi12 = 0.0;
		if ( iridescenceIOR < outsideIOR ) phi12 = PI;
		float phi21 = PI - phi12;
		vec3 baseIOR = Fresnel0ToIor( clamp( baseF0, 0.0, 0.9999 ) );		vec3 R1 = IorToFresnel0( baseIOR, iridescenceIOR );
		vec3 R23 = F_Schlick( R1, 1.0, cosTheta2 );
		vec3 phi23 = vec3( 0.0 );
		if ( baseIOR[ 0 ] < iridescenceIOR ) phi23[ 0 ] = PI;
		if ( baseIOR[ 1 ] < iridescenceIOR ) phi23[ 1 ] = PI;
		if ( baseIOR[ 2 ] < iridescenceIOR ) phi23[ 2 ] = PI;
		float OPD = 2.0 * iridescenceIOR * thinFilmThickness * cosTheta2;
		vec3 phi = vec3( phi21 ) + phi23;
		vec3 R123 = clamp( R12 * R23, 1e-5, 0.9999 );
		vec3 r123 = sqrt( R123 );
		vec3 Rs = pow2( T121 ) * R23 / ( vec3( 1.0 ) - R123 );
		vec3 C0 = R12 + Rs;
		I = C0;
		vec3 Cm = Rs - T121;
		for ( int m = 1; m <= 2; ++ m ) {
			Cm *= r123;
			vec3 Sm = 2.0 * evalSensitivity( float( m ) * OPD, float( m ) * phi );
			I += Cm * Sm;
		}
		return max( I, vec3( 0.0 ) );
	}
#endif`,cd=`#ifdef USE_BUMPMAP
	uniform sampler2D bumpMap;
	uniform float bumpScale;
	vec2 dHdxy_fwd() {
		vec2 dSTdx = dFdx( vBumpMapUv );
		vec2 dSTdy = dFdy( vBumpMapUv );
		float Hll = bumpScale * texture2D( bumpMap, vBumpMapUv ).x;
		float dBx = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdx ).x - Hll;
		float dBy = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdy ).x - Hll;
		return vec2( dBx, dBy );
	}
	vec3 perturbNormalArb( vec3 surf_pos, vec3 surf_norm, vec2 dHdxy, float faceDirection ) {
		vec3 vSigmaX = normalize( dFdx( surf_pos.xyz ) );
		vec3 vSigmaY = normalize( dFdy( surf_pos.xyz ) );
		vec3 vN = surf_norm;
		vec3 R1 = cross( vSigmaY, vN );
		vec3 R2 = cross( vN, vSigmaX );
		float fDet = dot( vSigmaX, R1 ) * faceDirection;
		vec3 vGrad = sign( fDet ) * ( dHdxy.x * R1 + dHdxy.y * R2 );
		return normalize( abs( fDet ) * surf_norm - vGrad );
	}
#endif`,hd=`#if NUM_CLIPPING_PLANES > 0
	vec4 plane;
	#ifdef ALPHA_TO_COVERAGE
		float distanceToPlane, distanceGradient;
		float clipOpacity = 1.0;
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
			distanceGradient = fwidth( distanceToPlane ) / 2.0;
			clipOpacity *= smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			if ( clipOpacity == 0.0 ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			float unionClipOpacity = 1.0;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
				distanceGradient = fwidth( distanceToPlane ) / 2.0;
				unionClipOpacity *= 1.0 - smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			}
			#pragma unroll_loop_end
			clipOpacity *= 1.0 - unionClipOpacity;
		#endif
		diffuseColor.a *= clipOpacity;
		if ( diffuseColor.a == 0.0 ) discard;
	#else
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			if ( dot( vClipPosition, plane.xyz ) > plane.w ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			bool clipped = true;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				clipped = ( dot( vClipPosition, plane.xyz ) > plane.w ) && clipped;
			}
			#pragma unroll_loop_end
			if ( clipped ) discard;
		#endif
	#endif
#endif`,ud=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
	uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];
#endif`,fd=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
#endif`,dd=`#if NUM_CLIPPING_PLANES > 0
	vClipPosition = - mvPosition.xyz;
#endif`,pd=`#if defined( USE_COLOR_ALPHA )
	diffuseColor *= vColor;
#elif defined( USE_COLOR )
	diffuseColor.rgb *= vColor;
#endif`,md=`#if defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#elif defined( USE_COLOR )
	varying vec3 vColor;
#endif`,gd=`#if defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#elif defined( USE_COLOR ) || defined( USE_INSTANCING_COLOR )
	varying vec3 vColor;
#endif`,_d=`#if defined( USE_COLOR_ALPHA )
	vColor = vec4( 1.0 );
#elif defined( USE_COLOR ) || defined( USE_INSTANCING_COLOR )
	vColor = vec3( 1.0 );
#endif
#ifdef USE_COLOR
	vColor *= color;
#endif
#ifdef USE_INSTANCING_COLOR
	vColor.xyz *= instanceColor.xyz;
#endif`,yd=`#define PI 3.141592653589793
#define PI2 6.283185307179586
#define PI_HALF 1.5707963267948966
#define RECIPROCAL_PI 0.3183098861837907
#define RECIPROCAL_PI2 0.15915494309189535
#define EPSILON 1e-6
#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
#define whiteComplement( a ) ( 1.0 - saturate( a ) )
float pow2( const in float x ) { return x*x; }
vec3 pow2( const in vec3 x ) { return x*x; }
float pow3( const in float x ) { return x*x*x; }
float pow4( const in float x ) { float x2 = x*x; return x2*x2; }
float max3( const in vec3 v ) { return max( max( v.x, v.y ), v.z ); }
float average( const in vec3 v ) { return dot( v, vec3( 0.3333333 ) ); }
highp float rand( const in vec2 uv ) {
	const highp float a = 12.9898, b = 78.233, c = 43758.5453;
	highp float dt = dot( uv.xy, vec2( a,b ) ), sn = mod( dt, PI );
	return fract( sin( sn ) * c );
}
#ifdef HIGH_PRECISION
	float precisionSafeLength( vec3 v ) { return length( v ); }
#else
	float precisionSafeLength( vec3 v ) {
		float maxComponent = max3( abs( v ) );
		return length( v / maxComponent ) * maxComponent;
	}
#endif
struct IncidentLight {
	vec3 color;
	vec3 direction;
	bool visible;
};
struct ReflectedLight {
	vec3 directDiffuse;
	vec3 directSpecular;
	vec3 indirectDiffuse;
	vec3 indirectSpecular;
};
#ifdef USE_ALPHAHASH
	varying vec3 vPosition;
#endif
vec3 transformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );
}
vec3 inverseTransformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( vec4( dir, 0.0 ) * matrix ).xyz );
}
mat3 transposeMat3( const in mat3 m ) {
	mat3 tmp;
	tmp[ 0 ] = vec3( m[ 0 ].x, m[ 1 ].x, m[ 2 ].x );
	tmp[ 1 ] = vec3( m[ 0 ].y, m[ 1 ].y, m[ 2 ].y );
	tmp[ 2 ] = vec3( m[ 0 ].z, m[ 1 ].z, m[ 2 ].z );
	return tmp;
}
float luminance( const in vec3 rgb ) {
	const vec3 weights = vec3( 0.2126729, 0.7151522, 0.0721750 );
	return dot( weights, rgb );
}
bool isPerspectiveMatrix( mat4 m ) {
	return m[ 2 ][ 3 ] == - 1.0;
}
vec2 equirectUv( in vec3 dir ) {
	float u = atan( dir.z, dir.x ) * RECIPROCAL_PI2 + 0.5;
	float v = asin( clamp( dir.y, - 1.0, 1.0 ) ) * RECIPROCAL_PI + 0.5;
	return vec2( u, v );
}
vec3 BRDF_Lambert( const in vec3 diffuseColor ) {
	return RECIPROCAL_PI * diffuseColor;
}
vec3 F_Schlick( const in vec3 f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
}
float F_Schlick( const in float f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
} // validated`,xd=`#ifdef ENVMAP_TYPE_CUBE_UV
	#define cubeUV_minMipLevel 4.0
	#define cubeUV_minTileSize 16.0
	float getFace( vec3 direction ) {
		vec3 absDirection = abs( direction );
		float face = - 1.0;
		if ( absDirection.x > absDirection.z ) {
			if ( absDirection.x > absDirection.y )
				face = direction.x > 0.0 ? 0.0 : 3.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		} else {
			if ( absDirection.z > absDirection.y )
				face = direction.z > 0.0 ? 2.0 : 5.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		}
		return face;
	}
	vec2 getUV( vec3 direction, float face ) {
		vec2 uv;
		if ( face == 0.0 ) {
			uv = vec2( direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 1.0 ) {
			uv = vec2( - direction.x, - direction.z ) / abs( direction.y );
		} else if ( face == 2.0 ) {
			uv = vec2( - direction.x, direction.y ) / abs( direction.z );
		} else if ( face == 3.0 ) {
			uv = vec2( - direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 4.0 ) {
			uv = vec2( - direction.x, direction.z ) / abs( direction.y );
		} else {
			uv = vec2( direction.x, direction.y ) / abs( direction.z );
		}
		return 0.5 * ( uv + 1.0 );
	}
	vec3 bilinearCubeUV( sampler2D envMap, vec3 direction, float mipInt ) {
		float face = getFace( direction );
		float filterInt = max( cubeUV_minMipLevel - mipInt, 0.0 );
		mipInt = max( mipInt, cubeUV_minMipLevel );
		float faceSize = exp2( mipInt );
		highp vec2 uv = getUV( direction, face ) * ( faceSize - 2.0 ) + 1.0;
		if ( face > 2.0 ) {
			uv.y += faceSize;
			face -= 3.0;
		}
		uv.x += face * faceSize;
		uv.x += filterInt * 3.0 * cubeUV_minTileSize;
		uv.y += 4.0 * ( exp2( CUBEUV_MAX_MIP ) - faceSize );
		uv.x *= CUBEUV_TEXEL_WIDTH;
		uv.y *= CUBEUV_TEXEL_HEIGHT;
		#ifdef texture2DGradEXT
			return texture2DGradEXT( envMap, uv, vec2( 0.0 ), vec2( 0.0 ) ).rgb;
		#else
			return texture2D( envMap, uv ).rgb;
		#endif
	}
	#define cubeUV_r0 1.0
	#define cubeUV_m0 - 2.0
	#define cubeUV_r1 0.8
	#define cubeUV_m1 - 1.0
	#define cubeUV_r4 0.4
	#define cubeUV_m4 2.0
	#define cubeUV_r5 0.305
	#define cubeUV_m5 3.0
	#define cubeUV_r6 0.21
	#define cubeUV_m6 4.0
	float roughnessToMip( float roughness ) {
		float mip = 0.0;
		if ( roughness >= cubeUV_r1 ) {
			mip = ( cubeUV_r0 - roughness ) * ( cubeUV_m1 - cubeUV_m0 ) / ( cubeUV_r0 - cubeUV_r1 ) + cubeUV_m0;
		} else if ( roughness >= cubeUV_r4 ) {
			mip = ( cubeUV_r1 - roughness ) * ( cubeUV_m4 - cubeUV_m1 ) / ( cubeUV_r1 - cubeUV_r4 ) + cubeUV_m1;
		} else if ( roughness >= cubeUV_r5 ) {
			mip = ( cubeUV_r4 - roughness ) * ( cubeUV_m5 - cubeUV_m4 ) / ( cubeUV_r4 - cubeUV_r5 ) + cubeUV_m4;
		} else if ( roughness >= cubeUV_r6 ) {
			mip = ( cubeUV_r5 - roughness ) * ( cubeUV_m6 - cubeUV_m5 ) / ( cubeUV_r5 - cubeUV_r6 ) + cubeUV_m5;
		} else {
			mip = - 2.0 * log2( 1.16 * roughness );		}
		return mip;
	}
	vec4 textureCubeUV( sampler2D envMap, vec3 sampleDir, float roughness ) {
		float mip = clamp( roughnessToMip( roughness ), cubeUV_m0, CUBEUV_MAX_MIP );
		float mipF = fract( mip );
		float mipInt = floor( mip );
		vec3 color0 = bilinearCubeUV( envMap, sampleDir, mipInt );
		if ( mipF == 0.0 ) {
			return vec4( color0, 1.0 );
		} else {
			vec3 color1 = bilinearCubeUV( envMap, sampleDir, mipInt + 1.0 );
			return vec4( mix( color0, color1, mipF ), 1.0 );
		}
	}
#endif`,vd=`vec3 transformedNormal = objectNormal;
#ifdef USE_TANGENT
	vec3 transformedTangent = objectTangent;
#endif
#ifdef USE_BATCHING
	mat3 bm = mat3( batchingMatrix );
	transformedNormal /= vec3( dot( bm[ 0 ], bm[ 0 ] ), dot( bm[ 1 ], bm[ 1 ] ), dot( bm[ 2 ], bm[ 2 ] ) );
	transformedNormal = bm * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = bm * transformedTangent;
	#endif
#endif
#ifdef USE_INSTANCING
	mat3 im = mat3( instanceMatrix );
	transformedNormal /= vec3( dot( im[ 0 ], im[ 0 ] ), dot( im[ 1 ], im[ 1 ] ), dot( im[ 2 ], im[ 2 ] ) );
	transformedNormal = im * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = im * transformedTangent;
	#endif
#endif
transformedNormal = normalMatrix * transformedNormal;
#ifdef FLIP_SIDED
	transformedNormal = - transformedNormal;
#endif
#ifdef USE_TANGENT
	transformedTangent = ( modelViewMatrix * vec4( transformedTangent, 0.0 ) ).xyz;
	#ifdef FLIP_SIDED
		transformedTangent = - transformedTangent;
	#endif
#endif`,Md=`#ifdef USE_DISPLACEMENTMAP
	uniform sampler2D displacementMap;
	uniform float displacementScale;
	uniform float displacementBias;
#endif`,Sd=`#ifdef USE_DISPLACEMENTMAP
	transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );
#endif`,bd=`#ifdef USE_EMISSIVEMAP
	vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
	totalEmissiveRadiance *= emissiveColor.rgb;
#endif`,Td=`#ifdef USE_EMISSIVEMAP
	uniform sampler2D emissiveMap;
#endif`,Ed="gl_FragColor = linearToOutputTexel( gl_FragColor );",wd=`
const mat3 LINEAR_SRGB_TO_LINEAR_DISPLAY_P3 = mat3(
	vec3( 0.8224621, 0.177538, 0.0 ),
	vec3( 0.0331941, 0.9668058, 0.0 ),
	vec3( 0.0170827, 0.0723974, 0.9105199 )
);
const mat3 LINEAR_DISPLAY_P3_TO_LINEAR_SRGB = mat3(
	vec3( 1.2249401, - 0.2249404, 0.0 ),
	vec3( - 0.0420569, 1.0420571, 0.0 ),
	vec3( - 0.0196376, - 0.0786361, 1.0982735 )
);
vec4 LinearSRGBToLinearDisplayP3( in vec4 value ) {
	return vec4( value.rgb * LINEAR_SRGB_TO_LINEAR_DISPLAY_P3, value.a );
}
vec4 LinearDisplayP3ToLinearSRGB( in vec4 value ) {
	return vec4( value.rgb * LINEAR_DISPLAY_P3_TO_LINEAR_SRGB, value.a );
}
vec4 LinearTransferOETF( in vec4 value ) {
	return value;
}
vec4 sRGBTransferOETF( in vec4 value ) {
	return vec4( mix( pow( value.rgb, vec3( 0.41666 ) ) * 1.055 - vec3( 0.055 ), value.rgb * 12.92, vec3( lessThanEqual( value.rgb, vec3( 0.0031308 ) ) ) ), value.a );
}
vec4 LinearToLinear( in vec4 value ) {
	return value;
}
vec4 LinearTosRGB( in vec4 value ) {
	return sRGBTransferOETF( value );
}`,Ad=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vec3 cameraToFrag;
		if ( isOrthographic ) {
			cameraToFrag = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToFrag = normalize( vWorldPosition - cameraPosition );
		}
		vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vec3 reflectVec = reflect( cameraToFrag, worldNormal );
		#else
			vec3 reflectVec = refract( cameraToFrag, worldNormal, refractionRatio );
		#endif
	#else
		vec3 reflectVec = vReflect;
	#endif
	#ifdef ENVMAP_TYPE_CUBE
		vec4 envColor = textureCube( envMap, vec3( flipEnvMap * reflectVec.x, reflectVec.yz ) );
	#else
		vec4 envColor = vec4( 0.0 );
	#endif
	#ifdef ENVMAP_BLENDING_MULTIPLY
		outgoingLight = mix( outgoingLight, outgoingLight * envColor.xyz, specularStrength * reflectivity );
	#elif defined( ENVMAP_BLENDING_MIX )
		outgoingLight = mix( outgoingLight, envColor.xyz, specularStrength * reflectivity );
	#elif defined( ENVMAP_BLENDING_ADD )
		outgoingLight += envColor.xyz * specularStrength * reflectivity;
	#endif
#endif`,Pd=`#ifdef USE_ENVMAP
	uniform float envMapIntensity;
	uniform float flipEnvMap;
	#ifdef ENVMAP_TYPE_CUBE
		uniform samplerCube envMap;
	#else
		uniform sampler2D envMap;
	#endif
	
#endif`,Cd=`#ifdef USE_ENVMAP
	uniform float reflectivity;
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		varying vec3 vWorldPosition;
		uniform float refractionRatio;
	#else
		varying vec3 vReflect;
	#endif
#endif`,Id=`#ifdef USE_ENVMAP
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		
		varying vec3 vWorldPosition;
	#else
		varying vec3 vReflect;
		uniform float refractionRatio;
	#endif
#endif`,Rd=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vWorldPosition = worldPosition.xyz;
	#else
		vec3 cameraToVertex;
		if ( isOrthographic ) {
			cameraToVertex = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToVertex = normalize( worldPosition.xyz - cameraPosition );
		}
		vec3 worldNormal = inverseTransformDirection( transformedNormal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vReflect = reflect( cameraToVertex, worldNormal );
		#else
			vReflect = refract( cameraToVertex, worldNormal, refractionRatio );
		#endif
	#endif
#endif`,Ld=`#ifdef USE_FOG
	vFogDepth = - mvPosition.z;
#endif`,Dd=`#ifdef USE_FOG
	varying float vFogDepth;
#endif`,Nd=`#ifdef USE_FOG
	#ifdef FOG_EXP2
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
	#else
		float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
	#endif
	gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`,Od=`#ifdef USE_FOG
	uniform vec3 fogColor;
	varying float vFogDepth;
	#ifdef FOG_EXP2
		uniform float fogDensity;
	#else
		uniform float fogNear;
		uniform float fogFar;
	#endif
#endif`,Ud=`#ifdef USE_GRADIENTMAP
	uniform sampler2D gradientMap;
#endif
vec3 getGradientIrradiance( vec3 normal, vec3 lightDirection ) {
	float dotNL = dot( normal, lightDirection );
	vec2 coord = vec2( dotNL * 0.5 + 0.5, 0.0 );
	#ifdef USE_GRADIENTMAP
		return vec3( texture2D( gradientMap, coord ).r );
	#else
		vec2 fw = fwidth( coord ) * 0.5;
		return mix( vec3( 0.7 ), vec3( 1.0 ), smoothstep( 0.7 - fw.x, 0.7 + fw.x, coord.x ) );
	#endif
}`,Fd=`#ifdef USE_LIGHTMAP
	vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
	vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;
	reflectedLight.indirectDiffuse += lightMapIrradiance;
#endif`,Bd=`#ifdef USE_LIGHTMAP
	uniform sampler2D lightMap;
	uniform float lightMapIntensity;
#endif`,zd=`LambertMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularStrength = specularStrength;`,kd=`varying vec3 vViewPosition;
struct LambertMaterial {
	vec3 diffuseColor;
	float specularStrength;
};
void RE_Direct_Lambert( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Lambert( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Lambert
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Lambert`,Vd=`uniform bool receiveShadow;
uniform vec3 ambientLightColor;
#if defined( USE_LIGHT_PROBES )
	uniform vec3 lightProbe[ 9 ];
#endif
vec3 shGetIrradianceAt( in vec3 normal, in vec3 shCoefficients[ 9 ] ) {
	float x = normal.x, y = normal.y, z = normal.z;
	vec3 result = shCoefficients[ 0 ] * 0.886227;
	result += shCoefficients[ 1 ] * 2.0 * 0.511664 * y;
	result += shCoefficients[ 2 ] * 2.0 * 0.511664 * z;
	result += shCoefficients[ 3 ] * 2.0 * 0.511664 * x;
	result += shCoefficients[ 4 ] * 2.0 * 0.429043 * x * y;
	result += shCoefficients[ 5 ] * 2.0 * 0.429043 * y * z;
	result += shCoefficients[ 6 ] * ( 0.743125 * z * z - 0.247708 );
	result += shCoefficients[ 7 ] * 2.0 * 0.429043 * x * z;
	result += shCoefficients[ 8 ] * 0.429043 * ( x * x - y * y );
	return result;
}
vec3 getLightProbeIrradiance( const in vec3 lightProbe[ 9 ], const in vec3 normal ) {
	vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
	vec3 irradiance = shGetIrradianceAt( worldNormal, lightProbe );
	return irradiance;
}
vec3 getAmbientLightIrradiance( const in vec3 ambientLightColor ) {
	vec3 irradiance = ambientLightColor;
	return irradiance;
}
float getDistanceAttenuation( const in float lightDistance, const in float cutoffDistance, const in float decayExponent ) {
	#if defined ( LEGACY_LIGHTS )
		if ( cutoffDistance > 0.0 && decayExponent > 0.0 ) {
			return pow( saturate( - lightDistance / cutoffDistance + 1.0 ), decayExponent );
		}
		return 1.0;
	#else
		float distanceFalloff = 1.0 / max( pow( lightDistance, decayExponent ), 0.01 );
		if ( cutoffDistance > 0.0 ) {
			distanceFalloff *= pow2( saturate( 1.0 - pow4( lightDistance / cutoffDistance ) ) );
		}
		return distanceFalloff;
	#endif
}
float getSpotAttenuation( const in float coneCosine, const in float penumbraCosine, const in float angleCosine ) {
	return smoothstep( coneCosine, penumbraCosine, angleCosine );
}
#if NUM_DIR_LIGHTS > 0
	struct DirectionalLight {
		vec3 direction;
		vec3 color;
	};
	uniform DirectionalLight directionalLights[ NUM_DIR_LIGHTS ];
	void getDirectionalLightInfo( const in DirectionalLight directionalLight, out IncidentLight light ) {
		light.color = directionalLight.color;
		light.direction = directionalLight.direction;
		light.visible = true;
	}
#endif
#if NUM_POINT_LIGHTS > 0
	struct PointLight {
		vec3 position;
		vec3 color;
		float distance;
		float decay;
	};
	uniform PointLight pointLights[ NUM_POINT_LIGHTS ];
	void getPointLightInfo( const in PointLight pointLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = pointLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float lightDistance = length( lVector );
		light.color = pointLight.color;
		light.color *= getDistanceAttenuation( lightDistance, pointLight.distance, pointLight.decay );
		light.visible = ( light.color != vec3( 0.0 ) );
	}
#endif
#if NUM_SPOT_LIGHTS > 0
	struct SpotLight {
		vec3 position;
		vec3 direction;
		vec3 color;
		float distance;
		float decay;
		float coneCos;
		float penumbraCos;
	};
	uniform SpotLight spotLights[ NUM_SPOT_LIGHTS ];
	void getSpotLightInfo( const in SpotLight spotLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = spotLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float angleCos = dot( light.direction, spotLight.direction );
		float spotAttenuation = getSpotAttenuation( spotLight.coneCos, spotLight.penumbraCos, angleCos );
		if ( spotAttenuation > 0.0 ) {
			float lightDistance = length( lVector );
			light.color = spotLight.color * spotAttenuation;
			light.color *= getDistanceAttenuation( lightDistance, spotLight.distance, spotLight.decay );
			light.visible = ( light.color != vec3( 0.0 ) );
		} else {
			light.color = vec3( 0.0 );
			light.visible = false;
		}
	}
#endif
#if NUM_RECT_AREA_LIGHTS > 0
	struct RectAreaLight {
		vec3 color;
		vec3 position;
		vec3 halfWidth;
		vec3 halfHeight;
	};
	uniform sampler2D ltc_1;	uniform sampler2D ltc_2;
	uniform RectAreaLight rectAreaLights[ NUM_RECT_AREA_LIGHTS ];
#endif
#if NUM_HEMI_LIGHTS > 0
	struct HemisphereLight {
		vec3 direction;
		vec3 skyColor;
		vec3 groundColor;
	};
	uniform HemisphereLight hemisphereLights[ NUM_HEMI_LIGHTS ];
	vec3 getHemisphereLightIrradiance( const in HemisphereLight hemiLight, const in vec3 normal ) {
		float dotNL = dot( normal, hemiLight.direction );
		float hemiDiffuseWeight = 0.5 * dotNL + 0.5;
		vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );
		return irradiance;
	}
#endif`,Hd=`#ifdef USE_ENVMAP
	vec3 getIBLIrradiance( const in vec3 normal ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, worldNormal, 1.0 );
			return PI * envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 reflectVec = reflect( - viewDir, normal );
			reflectVec = normalize( mix( reflectVec, normal, roughness * roughness) );
			reflectVec = inverseTransformDirection( reflectVec, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, reflectVec, roughness );
			return envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	#ifdef USE_ANISOTROPY
		vec3 getIBLAnisotropyRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness, const in vec3 bitangent, const in float anisotropy ) {
			#ifdef ENVMAP_TYPE_CUBE_UV
				vec3 bentNormal = cross( bitangent, viewDir );
				bentNormal = normalize( cross( bentNormal, bitangent ) );
				bentNormal = normalize( mix( bentNormal, normal, pow2( pow2( 1.0 - anisotropy * ( 1.0 - roughness ) ) ) ) );
				return getIBLRadiance( viewDir, bentNormal, roughness );
			#else
				return vec3( 0.0 );
			#endif
		}
	#endif
#endif`,Gd=`ToonMaterial material;
material.diffuseColor = diffuseColor.rgb;`,Xd=`varying vec3 vViewPosition;
struct ToonMaterial {
	vec3 diffuseColor;
};
void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 irradiance = getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Toon
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon`,Wd=`BlinnPhongMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularColor = specular;
material.specularShininess = shininess;
material.specularStrength = specularStrength;`,Yd=`varying vec3 vViewPosition;
struct BlinnPhongMaterial {
	vec3 diffuseColor;
	vec3 specularColor;
	float specularShininess;
	float specularStrength;
};
void RE_Direct_BlinnPhong( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
	reflectedLight.directSpecular += irradiance * BRDF_BlinnPhong( directLight.direction, geometryViewDir, geometryNormal, material.specularColor, material.specularShininess ) * material.specularStrength;
}
void RE_IndirectDiffuse_BlinnPhong( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_BlinnPhong
#define RE_IndirectDiffuse		RE_IndirectDiffuse_BlinnPhong`,qd=`PhysicalMaterial material;
material.diffuseColor = diffuseColor.rgb * ( 1.0 - metalnessFactor );
vec3 dxy = max( abs( dFdx( nonPerturbedNormal ) ), abs( dFdy( nonPerturbedNormal ) ) );
float geometryRoughness = max( max( dxy.x, dxy.y ), dxy.z );
material.roughness = max( roughnessFactor, 0.0525 );material.roughness += geometryRoughness;
material.roughness = min( material.roughness, 1.0 );
#ifdef IOR
	material.ior = ior;
	#ifdef USE_SPECULAR
		float specularIntensityFactor = specularIntensity;
		vec3 specularColorFactor = specularColor;
		#ifdef USE_SPECULAR_COLORMAP
			specularColorFactor *= texture2D( specularColorMap, vSpecularColorMapUv ).rgb;
		#endif
		#ifdef USE_SPECULAR_INTENSITYMAP
			specularIntensityFactor *= texture2D( specularIntensityMap, vSpecularIntensityMapUv ).a;
		#endif
		material.specularF90 = mix( specularIntensityFactor, 1.0, metalnessFactor );
	#else
		float specularIntensityFactor = 1.0;
		vec3 specularColorFactor = vec3( 1.0 );
		material.specularF90 = 1.0;
	#endif
	material.specularColor = mix( min( pow2( ( material.ior - 1.0 ) / ( material.ior + 1.0 ) ) * specularColorFactor, vec3( 1.0 ) ) * specularIntensityFactor, diffuseColor.rgb, metalnessFactor );
#else
	material.specularColor = mix( vec3( 0.04 ), diffuseColor.rgb, metalnessFactor );
	material.specularF90 = 1.0;
#endif
#ifdef USE_CLEARCOAT
	material.clearcoat = clearcoat;
	material.clearcoatRoughness = clearcoatRoughness;
	material.clearcoatF0 = vec3( 0.04 );
	material.clearcoatF90 = 1.0;
	#ifdef USE_CLEARCOATMAP
		material.clearcoat *= texture2D( clearcoatMap, vClearcoatMapUv ).x;
	#endif
	#ifdef USE_CLEARCOAT_ROUGHNESSMAP
		material.clearcoatRoughness *= texture2D( clearcoatRoughnessMap, vClearcoatRoughnessMapUv ).y;
	#endif
	material.clearcoat = saturate( material.clearcoat );	material.clearcoatRoughness = max( material.clearcoatRoughness, 0.0525 );
	material.clearcoatRoughness += geometryRoughness;
	material.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );
#endif
#ifdef USE_IRIDESCENCE
	material.iridescence = iridescence;
	material.iridescenceIOR = iridescenceIOR;
	#ifdef USE_IRIDESCENCEMAP
		material.iridescence *= texture2D( iridescenceMap, vIridescenceMapUv ).r;
	#endif
	#ifdef USE_IRIDESCENCE_THICKNESSMAP
		material.iridescenceThickness = (iridescenceThicknessMaximum - iridescenceThicknessMinimum) * texture2D( iridescenceThicknessMap, vIridescenceThicknessMapUv ).g + iridescenceThicknessMinimum;
	#else
		material.iridescenceThickness = iridescenceThicknessMaximum;
	#endif
#endif
#ifdef USE_SHEEN
	material.sheenColor = sheenColor;
	#ifdef USE_SHEEN_COLORMAP
		material.sheenColor *= texture2D( sheenColorMap, vSheenColorMapUv ).rgb;
	#endif
	material.sheenRoughness = clamp( sheenRoughness, 0.07, 1.0 );
	#ifdef USE_SHEEN_ROUGHNESSMAP
		material.sheenRoughness *= texture2D( sheenRoughnessMap, vSheenRoughnessMapUv ).a;
	#endif
#endif
#ifdef USE_ANISOTROPY
	#ifdef USE_ANISOTROPYMAP
		mat2 anisotropyMat = mat2( anisotropyVector.x, anisotropyVector.y, - anisotropyVector.y, anisotropyVector.x );
		vec3 anisotropyPolar = texture2D( anisotropyMap, vAnisotropyMapUv ).rgb;
		vec2 anisotropyV = anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b;
	#else
		vec2 anisotropyV = anisotropyVector;
	#endif
	material.anisotropy = length( anisotropyV );
	if( material.anisotropy == 0.0 ) {
		anisotropyV = vec2( 1.0, 0.0 );
	} else {
		anisotropyV /= material.anisotropy;
		material.anisotropy = saturate( material.anisotropy );
	}
	material.alphaT = mix( pow2( material.roughness ), 1.0, pow2( material.anisotropy ) );
	material.anisotropyT = tbn[ 0 ] * anisotropyV.x + tbn[ 1 ] * anisotropyV.y;
	material.anisotropyB = tbn[ 1 ] * anisotropyV.x - tbn[ 0 ] * anisotropyV.y;
#endif`,Zd=`struct PhysicalMaterial {
	vec3 diffuseColor;
	float roughness;
	vec3 specularColor;
	float specularF90;
	#ifdef USE_CLEARCOAT
		float clearcoat;
		float clearcoatRoughness;
		vec3 clearcoatF0;
		float clearcoatF90;
	#endif
	#ifdef USE_IRIDESCENCE
		float iridescence;
		float iridescenceIOR;
		float iridescenceThickness;
		vec3 iridescenceFresnel;
		vec3 iridescenceF0;
	#endif
	#ifdef USE_SHEEN
		vec3 sheenColor;
		float sheenRoughness;
	#endif
	#ifdef IOR
		float ior;
	#endif
	#ifdef USE_TRANSMISSION
		float transmission;
		float transmissionAlpha;
		float thickness;
		float attenuationDistance;
		vec3 attenuationColor;
	#endif
	#ifdef USE_ANISOTROPY
		float anisotropy;
		float alphaT;
		vec3 anisotropyT;
		vec3 anisotropyB;
	#endif
};
vec3 clearcoatSpecularDirect = vec3( 0.0 );
vec3 clearcoatSpecularIndirect = vec3( 0.0 );
vec3 sheenSpecularDirect = vec3( 0.0 );
vec3 sheenSpecularIndirect = vec3(0.0 );
vec3 Schlick_to_F0( const in vec3 f, const in float f90, const in float dotVH ) {
    float x = clamp( 1.0 - dotVH, 0.0, 1.0 );
    float x2 = x * x;
    float x5 = clamp( x * x2 * x2, 0.0, 0.9999 );
    return ( f - vec3( f90 ) * x5 ) / ( 1.0 - x5 );
}
float V_GGX_SmithCorrelated( const in float alpha, const in float dotNL, const in float dotNV ) {
	float a2 = pow2( alpha );
	float gv = dotNL * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNV ) );
	float gl = dotNV * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNL ) );
	return 0.5 / max( gv + gl, EPSILON );
}
float D_GGX( const in float alpha, const in float dotNH ) {
	float a2 = pow2( alpha );
	float denom = pow2( dotNH ) * ( a2 - 1.0 ) + 1.0;
	return RECIPROCAL_PI * a2 / pow2( denom );
}
#ifdef USE_ANISOTROPY
	float V_GGX_SmithCorrelated_Anisotropic( const in float alphaT, const in float alphaB, const in float dotTV, const in float dotBV, const in float dotTL, const in float dotBL, const in float dotNV, const in float dotNL ) {
		float gv = dotNL * length( vec3( alphaT * dotTV, alphaB * dotBV, dotNV ) );
		float gl = dotNV * length( vec3( alphaT * dotTL, alphaB * dotBL, dotNL ) );
		float v = 0.5 / ( gv + gl );
		return saturate(v);
	}
	float D_GGX_Anisotropic( const in float alphaT, const in float alphaB, const in float dotNH, const in float dotTH, const in float dotBH ) {
		float a2 = alphaT * alphaB;
		highp vec3 v = vec3( alphaB * dotTH, alphaT * dotBH, a2 * dotNH );
		highp float v2 = dot( v, v );
		float w2 = a2 / v2;
		return RECIPROCAL_PI * a2 * pow2 ( w2 );
	}
#endif
#ifdef USE_CLEARCOAT
	vec3 BRDF_GGX_Clearcoat( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material) {
		vec3 f0 = material.clearcoatF0;
		float f90 = material.clearcoatF90;
		float roughness = material.clearcoatRoughness;
		float alpha = pow2( roughness );
		vec3 halfDir = normalize( lightDir + viewDir );
		float dotNL = saturate( dot( normal, lightDir ) );
		float dotNV = saturate( dot( normal, viewDir ) );
		float dotNH = saturate( dot( normal, halfDir ) );
		float dotVH = saturate( dot( viewDir, halfDir ) );
		vec3 F = F_Schlick( f0, f90, dotVH );
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
		return F * ( V * D );
	}
#endif
vec3 BRDF_GGX( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material ) {
	vec3 f0 = material.specularColor;
	float f90 = material.specularF90;
	float roughness = material.roughness;
	float alpha = pow2( roughness );
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( f0, f90, dotVH );
	#ifdef USE_IRIDESCENCE
		F = mix( F, material.iridescenceFresnel, material.iridescence );
	#endif
	#ifdef USE_ANISOTROPY
		float dotTL = dot( material.anisotropyT, lightDir );
		float dotTV = dot( material.anisotropyT, viewDir );
		float dotTH = dot( material.anisotropyT, halfDir );
		float dotBL = dot( material.anisotropyB, lightDir );
		float dotBV = dot( material.anisotropyB, viewDir );
		float dotBH = dot( material.anisotropyB, halfDir );
		float V = V_GGX_SmithCorrelated_Anisotropic( material.alphaT, alpha, dotTV, dotBV, dotTL, dotBL, dotNV, dotNL );
		float D = D_GGX_Anisotropic( material.alphaT, alpha, dotNH, dotTH, dotBH );
	#else
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
	#endif
	return F * ( V * D );
}
vec2 LTC_Uv( const in vec3 N, const in vec3 V, const in float roughness ) {
	const float LUT_SIZE = 64.0;
	const float LUT_SCALE = ( LUT_SIZE - 1.0 ) / LUT_SIZE;
	const float LUT_BIAS = 0.5 / LUT_SIZE;
	float dotNV = saturate( dot( N, V ) );
	vec2 uv = vec2( roughness, sqrt( 1.0 - dotNV ) );
	uv = uv * LUT_SCALE + LUT_BIAS;
	return uv;
}
float LTC_ClippedSphereFormFactor( const in vec3 f ) {
	float l = length( f );
	return max( ( l * l + f.z ) / ( l + 1.0 ), 0.0 );
}
vec3 LTC_EdgeVectorFormFactor( const in vec3 v1, const in vec3 v2 ) {
	float x = dot( v1, v2 );
	float y = abs( x );
	float a = 0.8543985 + ( 0.4965155 + 0.0145206 * y ) * y;
	float b = 3.4175940 + ( 4.1616724 + y ) * y;
	float v = a / b;
	float theta_sintheta = ( x > 0.0 ) ? v : 0.5 * inversesqrt( max( 1.0 - x * x, 1e-7 ) ) - v;
	return cross( v1, v2 ) * theta_sintheta;
}
vec3 LTC_Evaluate( const in vec3 N, const in vec3 V, const in vec3 P, const in mat3 mInv, const in vec3 rectCoords[ 4 ] ) {
	vec3 v1 = rectCoords[ 1 ] - rectCoords[ 0 ];
	vec3 v2 = rectCoords[ 3 ] - rectCoords[ 0 ];
	vec3 lightNormal = cross( v1, v2 );
	if( dot( lightNormal, P - rectCoords[ 0 ] ) < 0.0 ) return vec3( 0.0 );
	vec3 T1, T2;
	T1 = normalize( V - N * dot( V, N ) );
	T2 = - cross( N, T1 );
	mat3 mat = mInv * transposeMat3( mat3( T1, T2, N ) );
	vec3 coords[ 4 ];
	coords[ 0 ] = mat * ( rectCoords[ 0 ] - P );
	coords[ 1 ] = mat * ( rectCoords[ 1 ] - P );
	coords[ 2 ] = mat * ( rectCoords[ 2 ] - P );
	coords[ 3 ] = mat * ( rectCoords[ 3 ] - P );
	coords[ 0 ] = normalize( coords[ 0 ] );
	coords[ 1 ] = normalize( coords[ 1 ] );
	coords[ 2 ] = normalize( coords[ 2 ] );
	coords[ 3 ] = normalize( coords[ 3 ] );
	vec3 vectorFormFactor = vec3( 0.0 );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 0 ], coords[ 1 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 1 ], coords[ 2 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 2 ], coords[ 3 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 3 ], coords[ 0 ] );
	float result = LTC_ClippedSphereFormFactor( vectorFormFactor );
	return vec3( result );
}
#if defined( USE_SHEEN )
float D_Charlie( float roughness, float dotNH ) {
	float alpha = pow2( roughness );
	float invAlpha = 1.0 / alpha;
	float cos2h = dotNH * dotNH;
	float sin2h = max( 1.0 - cos2h, 0.0078125 );
	return ( 2.0 + invAlpha ) * pow( sin2h, invAlpha * 0.5 ) / ( 2.0 * PI );
}
float V_Neubelt( float dotNV, float dotNL ) {
	return saturate( 1.0 / ( 4.0 * ( dotNL + dotNV - dotNL * dotNV ) ) );
}
vec3 BRDF_Sheen( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, vec3 sheenColor, const in float sheenRoughness ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float D = D_Charlie( sheenRoughness, dotNH );
	float V = V_Neubelt( dotNV, dotNL );
	return sheenColor * ( D * V );
}
#endif
float IBLSheenBRDF( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	float r2 = roughness * roughness;
	float a = roughness < 0.25 ? -339.2 * r2 + 161.4 * roughness - 25.9 : -8.48 * r2 + 14.3 * roughness - 9.95;
	float b = roughness < 0.25 ? 44.0 * r2 - 23.7 * roughness + 3.26 : 1.97 * r2 - 3.27 * roughness + 0.72;
	float DG = exp( a * dotNV + b ) + ( roughness < 0.25 ? 0.0 : 0.1 * ( roughness - 0.25 ) );
	return saturate( DG * RECIPROCAL_PI );
}
vec2 DFGApprox( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	const vec4 c0 = vec4( - 1, - 0.0275, - 0.572, 0.022 );
	const vec4 c1 = vec4( 1, 0.0425, 1.04, - 0.04 );
	vec4 r = roughness * c0 + c1;
	float a004 = min( r.x * r.x, exp2( - 9.28 * dotNV ) ) * r.x + r.y;
	vec2 fab = vec2( - 1.04, 1.04 ) * a004 + r.zw;
	return fab;
}
vec3 EnvironmentBRDF( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness ) {
	vec2 fab = DFGApprox( normal, viewDir, roughness );
	return specularColor * fab.x + specularF90 * fab.y;
}
#ifdef USE_IRIDESCENCE
void computeMultiscatteringIridescence( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float iridescence, const in vec3 iridescenceF0, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#else
void computeMultiscattering( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#endif
	vec2 fab = DFGApprox( normal, viewDir, roughness );
	#ifdef USE_IRIDESCENCE
		vec3 Fr = mix( specularColor, iridescenceF0, iridescence );
	#else
		vec3 Fr = specularColor;
	#endif
	vec3 FssEss = Fr * fab.x + specularF90 * fab.y;
	float Ess = fab.x + fab.y;
	float Ems = 1.0 - Ess;
	vec3 Favg = Fr + ( 1.0 - Fr ) * 0.047619;	vec3 Fms = FssEss * Favg / ( 1.0 - Ems * Favg );
	singleScatter += FssEss;
	multiScatter += Fms * Ems;
}
#if NUM_RECT_AREA_LIGHTS > 0
	void RE_Direct_RectArea_Physical( const in RectAreaLight rectAreaLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
		vec3 normal = geometryNormal;
		vec3 viewDir = geometryViewDir;
		vec3 position = geometryPosition;
		vec3 lightPos = rectAreaLight.position;
		vec3 halfWidth = rectAreaLight.halfWidth;
		vec3 halfHeight = rectAreaLight.halfHeight;
		vec3 lightColor = rectAreaLight.color;
		float roughness = material.roughness;
		vec3 rectCoords[ 4 ];
		rectCoords[ 0 ] = lightPos + halfWidth - halfHeight;		rectCoords[ 1 ] = lightPos - halfWidth - halfHeight;
		rectCoords[ 2 ] = lightPos - halfWidth + halfHeight;
		rectCoords[ 3 ] = lightPos + halfWidth + halfHeight;
		vec2 uv = LTC_Uv( normal, viewDir, roughness );
		vec4 t1 = texture2D( ltc_1, uv );
		vec4 t2 = texture2D( ltc_2, uv );
		mat3 mInv = mat3(
			vec3( t1.x, 0, t1.y ),
			vec3(    0, 1,    0 ),
			vec3( t1.z, 0, t1.w )
		);
		vec3 fresnel = ( material.specularColor * t2.x + ( vec3( 1.0 ) - material.specularColor ) * t2.y );
		reflectedLight.directSpecular += lightColor * fresnel * LTC_Evaluate( normal, viewDir, position, mInv, rectCoords );
		reflectedLight.directDiffuse += lightColor * material.diffuseColor * LTC_Evaluate( normal, viewDir, position, mat3( 1.0 ), rectCoords );
	}
#endif
void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	#ifdef USE_CLEARCOAT
		float dotNLcc = saturate( dot( geometryClearcoatNormal, directLight.direction ) );
		vec3 ccIrradiance = dotNLcc * directLight.color;
		clearcoatSpecularDirect += ccIrradiance * BRDF_GGX_Clearcoat( directLight.direction, geometryViewDir, geometryClearcoatNormal, material );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularDirect += irradiance * BRDF_Sheen( directLight.direction, geometryViewDir, geometryNormal, material.sheenColor, material.sheenRoughness );
	#endif
	reflectedLight.directSpecular += irradiance * BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectSpecular_Physical( const in vec3 radiance, const in vec3 irradiance, const in vec3 clearcoatRadiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect += clearcoatRadiance * EnvironmentBRDF( geometryClearcoatNormal, geometryViewDir, material.clearcoatF0, material.clearcoatF90, material.clearcoatRoughness );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularIndirect += irradiance * material.sheenColor * IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
	#endif
	vec3 singleScattering = vec3( 0.0 );
	vec3 multiScattering = vec3( 0.0 );
	vec3 cosineWeightedIrradiance = irradiance * RECIPROCAL_PI;
	#ifdef USE_IRIDESCENCE
		computeMultiscatteringIridescence( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.iridescence, material.iridescenceFresnel, material.roughness, singleScattering, multiScattering );
	#else
		computeMultiscattering( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.roughness, singleScattering, multiScattering );
	#endif
	vec3 totalScattering = singleScattering + multiScattering;
	vec3 diffuse = material.diffuseColor * ( 1.0 - max( max( totalScattering.r, totalScattering.g ), totalScattering.b ) );
	reflectedLight.indirectSpecular += radiance * singleScattering;
	reflectedLight.indirectSpecular += multiScattering * cosineWeightedIrradiance;
	reflectedLight.indirectDiffuse += diffuse * cosineWeightedIrradiance;
}
#define RE_Direct				RE_Direct_Physical
#define RE_Direct_RectArea		RE_Direct_RectArea_Physical
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Physical
#define RE_IndirectSpecular		RE_IndirectSpecular_Physical
float computeSpecularOcclusion( const in float dotNV, const in float ambientOcclusion, const in float roughness ) {
	return saturate( pow( dotNV + ambientOcclusion, exp2( - 16.0 * roughness - 1.0 ) ) - 1.0 + ambientOcclusion );
}`,Jd=`
vec3 geometryPosition = - vViewPosition;
vec3 geometryNormal = normal;
vec3 geometryViewDir = ( isOrthographic ) ? vec3( 0, 0, 1 ) : normalize( vViewPosition );
vec3 geometryClearcoatNormal = vec3( 0.0 );
#ifdef USE_CLEARCOAT
	geometryClearcoatNormal = clearcoatNormal;
#endif
#ifdef USE_IRIDESCENCE
	float dotNVi = saturate( dot( normal, geometryViewDir ) );
	if ( material.iridescenceThickness == 0.0 ) {
		material.iridescence = 0.0;
	} else {
		material.iridescence = saturate( material.iridescence );
	}
	if ( material.iridescence > 0.0 ) {
		material.iridescenceFresnel = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.specularColor );
		material.iridescenceF0 = Schlick_to_F0( material.iridescenceFresnel, 1.0, dotNVi );
	}
#endif
IncidentLight directLight;
#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )
	PointLight pointLight;
	#if defined( USE_SHADOWMAP ) && NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHTS; i ++ ) {
		pointLight = pointLights[ i ];
		getPointLightInfo( pointLight, geometryPosition, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_POINT_LIGHT_SHADOWS )
		pointLightShadow = pointLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getPointShadow( pointShadowMap[ i ], pointLightShadow.shadowMapSize, pointLightShadow.shadowBias, pointLightShadow.shadowRadius, vPointShadowCoord[ i ], pointLightShadow.shadowCameraNear, pointLightShadow.shadowCameraFar ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_SPOT_LIGHTS > 0 ) && defined( RE_Direct )
	SpotLight spotLight;
	vec4 spotColor;
	vec3 spotLightCoord;
	bool inSpotLightMap;
	#if defined( USE_SHADOWMAP ) && NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHTS; i ++ ) {
		spotLight = spotLights[ i ];
		getSpotLightInfo( spotLight, geometryPosition, directLight );
		#if ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#define SPOT_LIGHT_MAP_INDEX UNROLLED_LOOP_INDEX
		#elif ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		#define SPOT_LIGHT_MAP_INDEX NUM_SPOT_LIGHT_MAPS
		#else
		#define SPOT_LIGHT_MAP_INDEX ( UNROLLED_LOOP_INDEX - NUM_SPOT_LIGHT_SHADOWS + NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#endif
		#if ( SPOT_LIGHT_MAP_INDEX < NUM_SPOT_LIGHT_MAPS )
			spotLightCoord = vSpotLightCoord[ i ].xyz / vSpotLightCoord[ i ].w;
			inSpotLightMap = all( lessThan( abs( spotLightCoord * 2. - 1. ), vec3( 1.0 ) ) );
			spotColor = texture2D( spotLightMap[ SPOT_LIGHT_MAP_INDEX ], spotLightCoord.xy );
			directLight.color = inSpotLightMap ? directLight.color * spotColor.rgb : directLight.color;
		#endif
		#undef SPOT_LIGHT_MAP_INDEX
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		spotLightShadow = spotLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( spotShadowMap[ i ], spotLightShadow.shadowMapSize, spotLightShadow.shadowBias, spotLightShadow.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
	DirectionalLight directionalLight;
	#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) {
		directionalLight = directionalLights[ i ];
		getDirectionalLightInfo( directionalLight, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )
		directionalLightShadow = directionalLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )
	RectAreaLight rectAreaLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_RECT_AREA_LIGHTS; i ++ ) {
		rectAreaLight = rectAreaLights[ i ];
		RE_Direct_RectArea( rectAreaLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if defined( RE_IndirectDiffuse )
	vec3 iblIrradiance = vec3( 0.0 );
	vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );
	#if defined( USE_LIGHT_PROBES )
		irradiance += getLightProbeIrradiance( lightProbe, geometryNormal );
	#endif
	#if ( NUM_HEMI_LIGHTS > 0 )
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_HEMI_LIGHTS; i ++ ) {
			irradiance += getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal );
		}
		#pragma unroll_loop_end
	#endif
#endif
#if defined( RE_IndirectSpecular )
	vec3 radiance = vec3( 0.0 );
	vec3 clearcoatRadiance = vec3( 0.0 );
#endif`,Kd=`#if defined( RE_IndirectDiffuse )
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;
		irradiance += lightMapIrradiance;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD ) && defined( ENVMAP_TYPE_CUBE_UV )
		iblIrradiance += getIBLIrradiance( geometryNormal );
	#endif
#endif
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
	#ifdef USE_ANISOTROPY
		radiance += getIBLAnisotropyRadiance( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy );
	#else
		radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );
	#endif
	#ifdef USE_CLEARCOAT
		clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );
	#endif
#endif`,$d=`#if defined( RE_IndirectDiffuse )
	RE_IndirectDiffuse( irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif
#if defined( RE_IndirectSpecular )
	RE_IndirectSpecular( radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif`,jd=`#if defined( USE_LOGDEPTHBUF ) && defined( USE_LOGDEPTHBUF_EXT )
	gl_FragDepthEXT = vIsPerspective == 0.0 ? gl_FragCoord.z : log2( vFragDepth ) * logDepthBufFC * 0.5;
#endif`,Qd=`#if defined( USE_LOGDEPTHBUF ) && defined( USE_LOGDEPTHBUF_EXT )
	uniform float logDepthBufFC;
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,tp=`#ifdef USE_LOGDEPTHBUF
	#ifdef USE_LOGDEPTHBUF_EXT
		varying float vFragDepth;
		varying float vIsPerspective;
	#else
		uniform float logDepthBufFC;
	#endif
#endif`,ep=`#ifdef USE_LOGDEPTHBUF
	#ifdef USE_LOGDEPTHBUF_EXT
		vFragDepth = 1.0 + gl_Position.w;
		vIsPerspective = float( isPerspectiveMatrix( projectionMatrix ) );
	#else
		if ( isPerspectiveMatrix( projectionMatrix ) ) {
			gl_Position.z = log2( max( EPSILON, gl_Position.w + 1.0 ) ) * logDepthBufFC - 1.0;
			gl_Position.z *= gl_Position.w;
		}
	#endif
#endif`,np=`#ifdef USE_MAP
	vec4 sampledDiffuseColor = texture2D( map, vMapUv );
	#ifdef DECODE_VIDEO_TEXTURE
		sampledDiffuseColor = vec4( mix( pow( sampledDiffuseColor.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), sampledDiffuseColor.rgb * 0.0773993808, vec3( lessThanEqual( sampledDiffuseColor.rgb, vec3( 0.04045 ) ) ) ), sampledDiffuseColor.w );
	
	#endif
	diffuseColor *= sampledDiffuseColor;
#endif`,ip=`#ifdef USE_MAP
	uniform sampler2D map;
#endif`,sp=`#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
	#if defined( USE_POINTS_UV )
		vec2 uv = vUv;
	#else
		vec2 uv = ( uvTransform * vec3( gl_PointCoord.x, 1.0 - gl_PointCoord.y, 1 ) ).xy;
	#endif
#endif
#ifdef USE_MAP
	diffuseColor *= texture2D( map, uv );
#endif
#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, uv ).g;
#endif`,rp=`#if defined( USE_POINTS_UV )
	varying vec2 vUv;
#else
	#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
		uniform mat3 uvTransform;
	#endif
#endif
#ifdef USE_MAP
	uniform sampler2D map;
#endif
#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,op=`float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
	vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv );
	metalnessFactor *= texelMetalness.b;
#endif`,ap=`#ifdef USE_METALNESSMAP
	uniform sampler2D metalnessMap;
#endif`,lp=`#if defined( USE_MORPHCOLORS ) && defined( MORPHTARGETS_TEXTURE )
	vColor *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		#if defined( USE_COLOR_ALPHA )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ) * morphTargetInfluences[ i ];
		#elif defined( USE_COLOR )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ).rgb * morphTargetInfluences[ i ];
		#endif
	}
#endif`,cp=`#ifdef USE_MORPHNORMALS
	objectNormal *= morphTargetBaseInfluence;
	#ifdef MORPHTARGETS_TEXTURE
		for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
			if ( morphTargetInfluences[ i ] != 0.0 ) objectNormal += getMorph( gl_VertexID, i, 1 ).xyz * morphTargetInfluences[ i ];
		}
	#else
		objectNormal += morphNormal0 * morphTargetInfluences[ 0 ];
		objectNormal += morphNormal1 * morphTargetInfluences[ 1 ];
		objectNormal += morphNormal2 * morphTargetInfluences[ 2 ];
		objectNormal += morphNormal3 * morphTargetInfluences[ 3 ];
	#endif
#endif`,hp=`#ifdef USE_MORPHTARGETS
	uniform float morphTargetBaseInfluence;
	#ifdef MORPHTARGETS_TEXTURE
		uniform float morphTargetInfluences[ MORPHTARGETS_COUNT ];
		uniform sampler2DArray morphTargetsTexture;
		uniform ivec2 morphTargetsTextureSize;
		vec4 getMorph( const in int vertexIndex, const in int morphTargetIndex, const in int offset ) {
			int texelIndex = vertexIndex * MORPHTARGETS_TEXTURE_STRIDE + offset;
			int y = texelIndex / morphTargetsTextureSize.x;
			int x = texelIndex - y * morphTargetsTextureSize.x;
			ivec3 morphUV = ivec3( x, y, morphTargetIndex );
			return texelFetch( morphTargetsTexture, morphUV, 0 );
		}
	#else
		#ifndef USE_MORPHNORMALS
			uniform float morphTargetInfluences[ 8 ];
		#else
			uniform float morphTargetInfluences[ 4 ];
		#endif
	#endif
#endif`,up=`#ifdef USE_MORPHTARGETS
	transformed *= morphTargetBaseInfluence;
	#ifdef MORPHTARGETS_TEXTURE
		for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
			if ( morphTargetInfluences[ i ] != 0.0 ) transformed += getMorph( gl_VertexID, i, 0 ).xyz * morphTargetInfluences[ i ];
		}
	#else
		transformed += morphTarget0 * morphTargetInfluences[ 0 ];
		transformed += morphTarget1 * morphTargetInfluences[ 1 ];
		transformed += morphTarget2 * morphTargetInfluences[ 2 ];
		transformed += morphTarget3 * morphTargetInfluences[ 3 ];
		#ifndef USE_MORPHNORMALS
			transformed += morphTarget4 * morphTargetInfluences[ 4 ];
			transformed += morphTarget5 * morphTargetInfluences[ 5 ];
			transformed += morphTarget6 * morphTargetInfluences[ 6 ];
			transformed += morphTarget7 * morphTargetInfluences[ 7 ];
		#endif
	#endif
#endif`,fp=`float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef FLAT_SHADED
	vec3 fdx = dFdx( vViewPosition );
	vec3 fdy = dFdy( vViewPosition );
	vec3 normal = normalize( cross( fdx, fdy ) );
#else
	vec3 normal = normalize( vNormal );
	#ifdef DOUBLE_SIDED
		normal *= faceDirection;
	#endif
#endif
#if defined( USE_NORMALMAP_TANGENTSPACE ) || defined( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY )
	#ifdef USE_TANGENT
		mat3 tbn = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn = getTangentFrame( - vViewPosition, normal,
		#if defined( USE_NORMALMAP )
			vNormalMapUv
		#elif defined( USE_CLEARCOAT_NORMALMAP )
			vClearcoatNormalMapUv
		#else
			vUv
		#endif
		);
	#endif
	#if defined( DOUBLE_SIDED ) && ! defined( FLAT_SHADED )
		tbn[0] *= faceDirection;
		tbn[1] *= faceDirection;
	#endif
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	#ifdef USE_TANGENT
		mat3 tbn2 = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn2 = getTangentFrame( - vViewPosition, normal, vClearcoatNormalMapUv );
	#endif
	#if defined( DOUBLE_SIDED ) && ! defined( FLAT_SHADED )
		tbn2[0] *= faceDirection;
		tbn2[1] *= faceDirection;
	#endif
#endif
vec3 nonPerturbedNormal = normal;`,dp=`#ifdef USE_NORMALMAP_OBJECTSPACE
	normal = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#ifdef FLIP_SIDED
		normal = - normal;
	#endif
	#ifdef DOUBLE_SIDED
		normal = normal * faceDirection;
	#endif
	normal = normalize( normalMatrix * normal );
#elif defined( USE_NORMALMAP_TANGENTSPACE )
	vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	mapN.xy *= normalScale;
	normal = normalize( tbn * mapN );
#elif defined( USE_BUMPMAP )
	normal = perturbNormalArb( - vViewPosition, normal, dHdxy_fwd(), faceDirection );
#endif`,pp=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,mp=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,gp=`#ifndef FLAT_SHADED
	vNormal = normalize( transformedNormal );
	#ifdef USE_TANGENT
		vTangent = normalize( transformedTangent );
		vBitangent = normalize( cross( vNormal, vTangent ) * tangent.w );
	#endif
#endif`,_p=`#ifdef USE_NORMALMAP
	uniform sampler2D normalMap;
	uniform vec2 normalScale;
#endif
#ifdef USE_NORMALMAP_OBJECTSPACE
	uniform mat3 normalMatrix;
#endif
#if ! defined ( USE_TANGENT ) && ( defined ( USE_NORMALMAP_TANGENTSPACE ) || defined ( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY ) )
	mat3 getTangentFrame( vec3 eye_pos, vec3 surf_norm, vec2 uv ) {
		vec3 q0 = dFdx( eye_pos.xyz );
		vec3 q1 = dFdy( eye_pos.xyz );
		vec2 st0 = dFdx( uv.st );
		vec2 st1 = dFdy( uv.st );
		vec3 N = surf_norm;
		vec3 q1perp = cross( q1, N );
		vec3 q0perp = cross( N, q0 );
		vec3 T = q1perp * st0.x + q0perp * st1.x;
		vec3 B = q1perp * st0.y + q0perp * st1.y;
		float det = max( dot( T, T ), dot( B, B ) );
		float scale = ( det == 0.0 ) ? 0.0 : inversesqrt( det );
		return mat3( T * scale, B * scale, N );
	}
#endif`,yp=`#ifdef USE_CLEARCOAT
	vec3 clearcoatNormal = nonPerturbedNormal;
#endif`,xp=`#ifdef USE_CLEARCOAT_NORMALMAP
	vec3 clearcoatMapN = texture2D( clearcoatNormalMap, vClearcoatNormalMapUv ).xyz * 2.0 - 1.0;
	clearcoatMapN.xy *= clearcoatNormalScale;
	clearcoatNormal = normalize( tbn2 * clearcoatMapN );
#endif`,vp=`#ifdef USE_CLEARCOATMAP
	uniform sampler2D clearcoatMap;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform sampler2D clearcoatNormalMap;
	uniform vec2 clearcoatNormalScale;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform sampler2D clearcoatRoughnessMap;
#endif`,Mp=`#ifdef USE_IRIDESCENCEMAP
	uniform sampler2D iridescenceMap;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform sampler2D iridescenceThicknessMap;
#endif`,Sp=`#ifdef OPAQUE
diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
diffuseColor.a *= material.transmissionAlpha;
#endif
gl_FragColor = vec4( outgoingLight, diffuseColor.a );`,bp=`vec3 packNormalToRGB( const in vec3 normal ) {
	return normalize( normal ) * 0.5 + 0.5;
}
vec3 unpackRGBToNormal( const in vec3 rgb ) {
	return 2.0 * rgb.xyz - 1.0;
}
const float PackUpscale = 256. / 255.;const float UnpackDownscale = 255. / 256.;
const vec3 PackFactors = vec3( 256. * 256. * 256., 256. * 256., 256. );
const vec4 UnpackFactors = UnpackDownscale / vec4( PackFactors, 1. );
const float ShiftRight8 = 1. / 256.;
vec4 packDepthToRGBA( const in float v ) {
	vec4 r = vec4( fract( v * PackFactors ), v );
	r.yzw -= r.xyz * ShiftRight8;	return r * PackUpscale;
}
float unpackRGBAToDepth( const in vec4 v ) {
	return dot( v, UnpackFactors );
}
vec2 packDepthToRG( in highp float v ) {
	return packDepthToRGBA( v ).yx;
}
float unpackRGToDepth( const in highp vec2 v ) {
	return unpackRGBAToDepth( vec4( v.xy, 0.0, 0.0 ) );
}
vec4 pack2HalfToRGBA( vec2 v ) {
	vec4 r = vec4( v.x, fract( v.x * 255.0 ), v.y, fract( v.y * 255.0 ) );
	return vec4( r.x - r.y / 255.0, r.y, r.z - r.w / 255.0, r.w );
}
vec2 unpackRGBATo2Half( vec4 v ) {
	return vec2( v.x + ( v.y / 255.0 ), v.z + ( v.w / 255.0 ) );
}
float viewZToOrthographicDepth( const in float viewZ, const in float near, const in float far ) {
	return ( viewZ + near ) / ( near - far );
}
float orthographicDepthToViewZ( const in float depth, const in float near, const in float far ) {
	return depth * ( near - far ) - near;
}
float viewZToPerspectiveDepth( const in float viewZ, const in float near, const in float far ) {
	return ( ( near + viewZ ) * far ) / ( ( far - near ) * viewZ );
}
float perspectiveDepthToViewZ( const in float depth, const in float near, const in float far ) {
	return ( near * far ) / ( ( far - near ) * depth - far );
}`,Tp=`#ifdef PREMULTIPLIED_ALPHA
	gl_FragColor.rgb *= gl_FragColor.a;
#endif`,Ep=`vec4 mvPosition = vec4( transformed, 1.0 );
#ifdef USE_BATCHING
	mvPosition = batchingMatrix * mvPosition;
#endif
#ifdef USE_INSTANCING
	mvPosition = instanceMatrix * mvPosition;
#endif
mvPosition = modelViewMatrix * mvPosition;
gl_Position = projectionMatrix * mvPosition;`,wp=`#ifdef DITHERING
	gl_FragColor.rgb = dithering( gl_FragColor.rgb );
#endif`,Ap=`#ifdef DITHERING
	vec3 dithering( vec3 color ) {
		float grid_position = rand( gl_FragCoord.xy );
		vec3 dither_shift_RGB = vec3( 0.25 / 255.0, -0.25 / 255.0, 0.25 / 255.0 );
		dither_shift_RGB = mix( 2.0 * dither_shift_RGB, -2.0 * dither_shift_RGB, grid_position );
		return color + dither_shift_RGB;
	}
#endif`,Pp=`float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
	vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
	roughnessFactor *= texelRoughness.g;
#endif`,Cp=`#ifdef USE_ROUGHNESSMAP
	uniform sampler2D roughnessMap;
#endif`,Ip=`#if NUM_SPOT_LIGHT_COORDS > 0
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#if NUM_SPOT_LIGHT_MAPS > 0
	uniform sampler2D spotLightMap[ NUM_SPOT_LIGHT_MAPS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform sampler2D directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		uniform sampler2D spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		struct SpotLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform sampler2D pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
	float texture2DCompare( sampler2D depths, vec2 uv, float compare ) {
		return step( compare, unpackRGBAToDepth( texture2D( depths, uv ) ) );
	}
	vec2 texture2DDistribution( sampler2D shadow, vec2 uv ) {
		return unpackRGBATo2Half( texture2D( shadow, uv ) );
	}
	float VSMShadow (sampler2D shadow, vec2 uv, float compare ){
		float occlusion = 1.0;
		vec2 distribution = texture2DDistribution( shadow, uv );
		float hard_shadow = step( compare , distribution.x );
		if (hard_shadow != 1.0 ) {
			float distance = compare - distribution.x ;
			float variance = max( 0.00000, distribution.y * distribution.y );
			float softness_probability = variance / (variance + distance * distance );			softness_probability = clamp( ( softness_probability - 0.3 ) / ( 0.95 - 0.3 ), 0.0, 1.0 );			occlusion = clamp( max( hard_shadow, softness_probability ), 0.0, 1.0 );
		}
		return occlusion;
	}
	float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
		float shadow = 1.0;
		shadowCoord.xyz /= shadowCoord.w;
		shadowCoord.z += shadowBias;
		bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
		bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
		if ( frustumTest ) {
		#if defined( SHADOWMAP_TYPE_PCF )
			vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
			float dx0 = - texelSize.x * shadowRadius;
			float dy0 = - texelSize.y * shadowRadius;
			float dx1 = + texelSize.x * shadowRadius;
			float dy1 = + texelSize.y * shadowRadius;
			float dx2 = dx0 / 2.0;
			float dy2 = dy0 / 2.0;
			float dx3 = dx1 / 2.0;
			float dy3 = dy1 / 2.0;
			shadow = (
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy, shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, dy1 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy1 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, dy1 ), shadowCoord.z )
			) * ( 1.0 / 17.0 );
		#elif defined( SHADOWMAP_TYPE_PCF_SOFT )
			vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
			float dx = texelSize.x;
			float dy = texelSize.y;
			vec2 uv = shadowCoord.xy;
			vec2 f = fract( uv * shadowMapSize + 0.5 );
			uv -= f * texelSize;
			shadow = (
				texture2DCompare( shadowMap, uv, shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + vec2( dx, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + vec2( 0.0, dy ), shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + texelSize, shadowCoord.z ) +
				mix( texture2DCompare( shadowMap, uv + vec2( -dx, 0.0 ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, 0.0 ), shadowCoord.z ),
					 f.x ) +
				mix( texture2DCompare( shadowMap, uv + vec2( -dx, dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, dy ), shadowCoord.z ),
					 f.x ) +
				mix( texture2DCompare( shadowMap, uv + vec2( 0.0, -dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 0.0, 2.0 * dy ), shadowCoord.z ),
					 f.y ) +
				mix( texture2DCompare( shadowMap, uv + vec2( dx, -dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( dx, 2.0 * dy ), shadowCoord.z ),
					 f.y ) +
				mix( mix( texture2DCompare( shadowMap, uv + vec2( -dx, -dy ), shadowCoord.z ),
						  texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, -dy ), shadowCoord.z ),
						  f.x ),
					 mix( texture2DCompare( shadowMap, uv + vec2( -dx, 2.0 * dy ), shadowCoord.z ),
						  texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, 2.0 * dy ), shadowCoord.z ),
						  f.x ),
					 f.y )
			) * ( 1.0 / 9.0 );
		#elif defined( SHADOWMAP_TYPE_VSM )
			shadow = VSMShadow( shadowMap, shadowCoord.xy, shadowCoord.z );
		#else
			shadow = texture2DCompare( shadowMap, shadowCoord.xy, shadowCoord.z );
		#endif
		}
		return shadow;
	}
	vec2 cubeToUV( vec3 v, float texelSizeY ) {
		vec3 absV = abs( v );
		float scaleToCube = 1.0 / max( absV.x, max( absV.y, absV.z ) );
		absV *= scaleToCube;
		v *= scaleToCube * ( 1.0 - 2.0 * texelSizeY );
		vec2 planar = v.xy;
		float almostATexel = 1.5 * texelSizeY;
		float almostOne = 1.0 - almostATexel;
		if ( absV.z >= almostOne ) {
			if ( v.z > 0.0 )
				planar.x = 4.0 - v.x;
		} else if ( absV.x >= almostOne ) {
			float signX = sign( v.x );
			planar.x = v.z * signX + 2.0 * signX;
		} else if ( absV.y >= almostOne ) {
			float signY = sign( v.y );
			planar.x = v.x + 2.0 * signY + 2.0;
			planar.y = v.z * signY - 2.0;
		}
		return vec2( 0.125, 0.25 ) * planar + vec2( 0.375, 0.75 );
	}
	float getPointShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		vec2 texelSize = vec2( 1.0 ) / ( shadowMapSize * vec2( 4.0, 2.0 ) );
		vec3 lightToPosition = shadowCoord.xyz;
		float dp = ( length( lightToPosition ) - shadowCameraNear ) / ( shadowCameraFar - shadowCameraNear );		dp += shadowBias;
		vec3 bd3D = normalize( lightToPosition );
		#if defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_PCF_SOFT ) || defined( SHADOWMAP_TYPE_VSM )
			vec2 offset = vec2( - 1, 1 ) * shadowRadius * texelSize.y;
			return (
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xyy, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yyy, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xyx, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yyx, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xxy, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yxy, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xxx, texelSize.y ), dp ) +
				texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yxx, texelSize.y ), dp )
			) * ( 1.0 / 9.0 );
		#else
			return texture2DCompare( shadowMap, cubeToUV( bd3D, texelSize.y ), dp );
		#endif
	}
#endif`,Rp=`#if NUM_SPOT_LIGHT_COORDS > 0
	uniform mat4 spotLightMatrix[ NUM_SPOT_LIGHT_COORDS ];
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		struct SpotLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform mat4 pointShadowMatrix[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
#endif`,Lp=`#if ( defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 0 || NUM_POINT_LIGHT_SHADOWS > 0 ) ) || ( NUM_SPOT_LIGHT_COORDS > 0 )
	vec3 shadowWorldNormal = inverseTransformDirection( transformedNormal, viewMatrix );
	vec4 shadowWorldPosition;
#endif
#if defined( USE_SHADOWMAP )
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * directionalLightShadows[ i ].shadowNormalBias, 0 );
			vDirectionalShadowCoord[ i ] = directionalShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * pointLightShadows[ i ].shadowNormalBias, 0 );
			vPointShadowCoord[ i ] = pointShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
#endif
#if NUM_SPOT_LIGHT_COORDS > 0
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_COORDS; i ++ ) {
		shadowWorldPosition = worldPosition;
		#if ( defined( USE_SHADOWMAP ) && UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
			shadowWorldPosition.xyz += shadowWorldNormal * spotLightShadows[ i ].shadowNormalBias;
		#endif
		vSpotLightCoord[ i ] = spotLightMatrix[ i ] * shadowWorldPosition;
	}
	#pragma unroll_loop_end
#endif`,Dp=`float getShadowMask() {
	float shadow = 1.0;
	#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
		directionalLight = directionalLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( directionalShadowMap[ i ], directionalLight.shadowMapSize, directionalLight.shadowBias, directionalLight.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_SHADOWS; i ++ ) {
		spotLight = spotLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( spotShadowMap[ i ], spotLight.shadowMapSize, spotLight.shadowBias, spotLight.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
		pointLight = pointLightShadows[ i ];
		shadow *= receiveShadow ? getPointShadow( pointShadowMap[ i ], pointLight.shadowMapSize, pointLight.shadowBias, pointLight.shadowRadius, vPointShadowCoord[ i ], pointLight.shadowCameraNear, pointLight.shadowCameraFar ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#endif
	return shadow;
}`,Np=`#ifdef USE_SKINNING
	mat4 boneMatX = getBoneMatrix( skinIndex.x );
	mat4 boneMatY = getBoneMatrix( skinIndex.y );
	mat4 boneMatZ = getBoneMatrix( skinIndex.z );
	mat4 boneMatW = getBoneMatrix( skinIndex.w );
#endif`,Op=`#ifdef USE_SKINNING
	uniform mat4 bindMatrix;
	uniform mat4 bindMatrixInverse;
	uniform highp sampler2D boneTexture;
	mat4 getBoneMatrix( const in float i ) {
		int size = textureSize( boneTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( boneTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( boneTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( boneTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( boneTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
#endif`,Up=`#ifdef USE_SKINNING
	vec4 skinVertex = bindMatrix * vec4( transformed, 1.0 );
	vec4 skinned = vec4( 0.0 );
	skinned += boneMatX * skinVertex * skinWeight.x;
	skinned += boneMatY * skinVertex * skinWeight.y;
	skinned += boneMatZ * skinVertex * skinWeight.z;
	skinned += boneMatW * skinVertex * skinWeight.w;
	transformed = ( bindMatrixInverse * skinned ).xyz;
#endif`,Fp=`#ifdef USE_SKINNING
	mat4 skinMatrix = mat4( 0.0 );
	skinMatrix += skinWeight.x * boneMatX;
	skinMatrix += skinWeight.y * boneMatY;
	skinMatrix += skinWeight.z * boneMatZ;
	skinMatrix += skinWeight.w * boneMatW;
	skinMatrix = bindMatrixInverse * skinMatrix * bindMatrix;
	objectNormal = vec4( skinMatrix * vec4( objectNormal, 0.0 ) ).xyz;
	#ifdef USE_TANGENT
		objectTangent = vec4( skinMatrix * vec4( objectTangent, 0.0 ) ).xyz;
	#endif
#endif`,Bp=`float specularStrength;
#ifdef USE_SPECULARMAP
	vec4 texelSpecular = texture2D( specularMap, vSpecularMapUv );
	specularStrength = texelSpecular.r;
#else
	specularStrength = 1.0;
#endif`,zp=`#ifdef USE_SPECULARMAP
	uniform sampler2D specularMap;
#endif`,kp=`#if defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif`,Vp=`#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
uniform float toneMappingExposure;
vec3 LinearToneMapping( vec3 color ) {
	return saturate( toneMappingExposure * color );
}
vec3 ReinhardToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	return saturate( color / ( vec3( 1.0 ) + color ) );
}
vec3 OptimizedCineonToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	color = max( vec3( 0.0 ), color - 0.004 );
	return pow( ( color * ( 6.2 * color + 0.5 ) ) / ( color * ( 6.2 * color + 1.7 ) + 0.06 ), vec3( 2.2 ) );
}
vec3 RRTAndODTFit( vec3 v ) {
	vec3 a = v * ( v + 0.0245786 ) - 0.000090537;
	vec3 b = v * ( 0.983729 * v + 0.4329510 ) + 0.238081;
	return a / b;
}
vec3 ACESFilmicToneMapping( vec3 color ) {
	const mat3 ACESInputMat = mat3(
		vec3( 0.59719, 0.07600, 0.02840 ),		vec3( 0.35458, 0.90834, 0.13383 ),
		vec3( 0.04823, 0.01566, 0.83777 )
	);
	const mat3 ACESOutputMat = mat3(
		vec3(  1.60475, -0.10208, -0.00327 ),		vec3( -0.53108,  1.10813, -0.07276 ),
		vec3( -0.07367, -0.00605,  1.07602 )
	);
	color *= toneMappingExposure / 0.6;
	color = ACESInputMat * color;
	color = RRTAndODTFit( color );
	color = ACESOutputMat * color;
	return saturate( color );
}
const mat3 LINEAR_REC2020_TO_LINEAR_SRGB = mat3(
	vec3( 1.6605, - 0.1246, - 0.0182 ),
	vec3( - 0.5876, 1.1329, - 0.1006 ),
	vec3( - 0.0728, - 0.0083, 1.1187 )
);
const mat3 LINEAR_SRGB_TO_LINEAR_REC2020 = mat3(
	vec3( 0.6274, 0.0691, 0.0164 ),
	vec3( 0.3293, 0.9195, 0.0880 ),
	vec3( 0.0433, 0.0113, 0.8956 )
);
vec3 agxDefaultContrastApprox( vec3 x ) {
	vec3 x2 = x * x;
	vec3 x4 = x2 * x2;
	return + 15.5 * x4 * x2
		- 40.14 * x4 * x
		+ 31.96 * x4
		- 6.868 * x2 * x
		+ 0.4298 * x2
		+ 0.1191 * x
		- 0.00232;
}
vec3 AgXToneMapping( vec3 color ) {
	const mat3 AgXInsetMatrix = mat3(
		vec3( 0.856627153315983, 0.137318972929847, 0.11189821299995 ),
		vec3( 0.0951212405381588, 0.761241990602591, 0.0767994186031903 ),
		vec3( 0.0482516061458583, 0.101439036467562, 0.811302368396859 )
	);
	const mat3 AgXOutsetMatrix = mat3(
		vec3( 1.1271005818144368, - 0.1413297634984383, - 0.14132976349843826 ),
		vec3( - 0.11060664309660323, 1.157823702216272, - 0.11060664309660294 ),
		vec3( - 0.016493938717834573, - 0.016493938717834257, 1.2519364065950405 )
	);
	const float AgxMinEv = - 12.47393;	const float AgxMaxEv = 4.026069;
	color *= toneMappingExposure;
	color = LINEAR_SRGB_TO_LINEAR_REC2020 * color;
	color = AgXInsetMatrix * color;
	color = max( color, 1e-10 );	color = log2( color );
	color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );
	color = clamp( color, 0.0, 1.0 );
	color = agxDefaultContrastApprox( color );
	color = AgXOutsetMatrix * color;
	color = pow( max( vec3( 0.0 ), color ), vec3( 2.2 ) );
	color = LINEAR_REC2020_TO_LINEAR_SRGB * color;
	color = clamp( color, 0.0, 1.0 );
	return color;
}
vec3 CustomToneMapping( vec3 color ) { return color; }`,Hp=`#ifdef USE_TRANSMISSION
	material.transmission = transmission;
	material.transmissionAlpha = 1.0;
	material.thickness = thickness;
	material.attenuationDistance = attenuationDistance;
	material.attenuationColor = attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		material.transmission *= texture2D( transmissionMap, vTransmissionMapUv ).r;
	#endif
	#ifdef USE_THICKNESSMAP
		material.thickness *= texture2D( thicknessMap, vThicknessMapUv ).g;
	#endif
	vec3 pos = vWorldPosition;
	vec3 v = normalize( cameraPosition - pos );
	vec3 n = inverseTransformDirection( normal, viewMatrix );
	vec4 transmitted = getIBLVolumeRefraction(
		n, v, material.roughness, material.diffuseColor, material.specularColor, material.specularF90,
		pos, modelMatrix, viewMatrix, projectionMatrix, material.ior, material.thickness,
		material.attenuationColor, material.attenuationDistance );
	material.transmissionAlpha = mix( material.transmissionAlpha, transmitted.a, material.transmission );
	totalDiffuse = mix( totalDiffuse, transmitted.rgb, material.transmission );
#endif`,Gp=`#ifdef USE_TRANSMISSION
	uniform float transmission;
	uniform float thickness;
	uniform float attenuationDistance;
	uniform vec3 attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		uniform sampler2D transmissionMap;
	#endif
	#ifdef USE_THICKNESSMAP
		uniform sampler2D thicknessMap;
	#endif
	uniform vec2 transmissionSamplerSize;
	uniform sampler2D transmissionSamplerMap;
	uniform mat4 modelMatrix;
	uniform mat4 projectionMatrix;
	varying vec3 vWorldPosition;
	float w0( float a ) {
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - a + 3.0 ) - 3.0 ) + 1.0 );
	}
	float w1( float a ) {
		return ( 1.0 / 6.0 ) * ( a *  a * ( 3.0 * a - 6.0 ) + 4.0 );
	}
	float w2( float a ){
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - 3.0 * a + 3.0 ) + 3.0 ) + 1.0 );
	}
	float w3( float a ) {
		return ( 1.0 / 6.0 ) * ( a * a * a );
	}
	float g0( float a ) {
		return w0( a ) + w1( a );
	}
	float g1( float a ) {
		return w2( a ) + w3( a );
	}
	float h0( float a ) {
		return - 1.0 + w1( a ) / ( w0( a ) + w1( a ) );
	}
	float h1( float a ) {
		return 1.0 + w3( a ) / ( w2( a ) + w3( a ) );
	}
	vec4 bicubic( sampler2D tex, vec2 uv, vec4 texelSize, float lod ) {
		uv = uv * texelSize.zw + 0.5;
		vec2 iuv = floor( uv );
		vec2 fuv = fract( uv );
		float g0x = g0( fuv.x );
		float g1x = g1( fuv.x );
		float h0x = h0( fuv.x );
		float h1x = h1( fuv.x );
		float h0y = h0( fuv.y );
		float h1y = h1( fuv.y );
		vec2 p0 = ( vec2( iuv.x + h0x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p1 = ( vec2( iuv.x + h1x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p2 = ( vec2( iuv.x + h0x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		vec2 p3 = ( vec2( iuv.x + h1x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		return g0( fuv.y ) * ( g0x * textureLod( tex, p0, lod ) + g1x * textureLod( tex, p1, lod ) ) +
			g1( fuv.y ) * ( g0x * textureLod( tex, p2, lod ) + g1x * textureLod( tex, p3, lod ) );
	}
	vec4 textureBicubic( sampler2D sampler, vec2 uv, float lod ) {
		vec2 fLodSize = vec2( textureSize( sampler, int( lod ) ) );
		vec2 cLodSize = vec2( textureSize( sampler, int( lod + 1.0 ) ) );
		vec2 fLodSizeInv = 1.0 / fLodSize;
		vec2 cLodSizeInv = 1.0 / cLodSize;
		vec4 fSample = bicubic( sampler, uv, vec4( fLodSizeInv, fLodSize ), floor( lod ) );
		vec4 cSample = bicubic( sampler, uv, vec4( cLodSizeInv, cLodSize ), ceil( lod ) );
		return mix( fSample, cSample, fract( lod ) );
	}
	vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix ) {
		vec3 refractionVector = refract( - v, normalize( n ), 1.0 / ior );
		vec3 modelScale;
		modelScale.x = length( vec3( modelMatrix[ 0 ].xyz ) );
		modelScale.y = length( vec3( modelMatrix[ 1 ].xyz ) );
		modelScale.z = length( vec3( modelMatrix[ 2 ].xyz ) );
		return normalize( refractionVector ) * thickness * modelScale;
	}
	float applyIorToRoughness( const in float roughness, const in float ior ) {
		return roughness * clamp( ior * 2.0 - 2.0, 0.0, 1.0 );
	}
	vec4 getTransmissionSample( const in vec2 fragCoord, const in float roughness, const in float ior ) {
		float lod = log2( transmissionSamplerSize.x ) * applyIorToRoughness( roughness, ior );
		return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );
	}
	vec3 volumeAttenuation( const in float transmissionDistance, const in vec3 attenuationColor, const in float attenuationDistance ) {
		if ( isinf( attenuationDistance ) ) {
			return vec3( 1.0 );
		} else {
			vec3 attenuationCoefficient = -log( attenuationColor ) / attenuationDistance;
			vec3 transmittance = exp( - attenuationCoefficient * transmissionDistance );			return transmittance;
		}
	}
	vec4 getIBLVolumeRefraction( const in vec3 n, const in vec3 v, const in float roughness, const in vec3 diffuseColor,
		const in vec3 specularColor, const in float specularF90, const in vec3 position, const in mat4 modelMatrix,
		const in mat4 viewMatrix, const in mat4 projMatrix, const in float ior, const in float thickness,
		const in vec3 attenuationColor, const in float attenuationDistance ) {
		vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, ior, modelMatrix );
		vec3 refractedRayExit = position + transmissionRay;
		vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
		vec2 refractionCoords = ndcPos.xy / ndcPos.w;
		refractionCoords += 1.0;
		refractionCoords /= 2.0;
		vec4 transmittedLight = getTransmissionSample( refractionCoords, roughness, ior );
		vec3 transmittance = diffuseColor * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance );
		vec3 attenuatedColor = transmittance * transmittedLight.rgb;
		vec3 F = EnvironmentBRDF( n, v, specularColor, specularF90, roughness );
		float transmittanceFactor = ( transmittance.r + transmittance.g + transmittance.b ) / 3.0;
		return vec4( ( 1.0 - F ) * attenuatedColor, 1.0 - ( 1.0 - transmittedLight.a ) * transmittanceFactor );
	}
#endif`,Xp=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_SPECULARMAP
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,Wp=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	uniform mat3 mapTransform;
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	uniform mat3 alphaMapTransform;
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	uniform mat3 lightMapTransform;
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	uniform mat3 aoMapTransform;
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	uniform mat3 bumpMapTransform;
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	uniform mat3 normalMapTransform;
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_DISPLACEMENTMAP
	uniform mat3 displacementMapTransform;
	varying vec2 vDisplacementMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	uniform mat3 emissiveMapTransform;
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	uniform mat3 metalnessMapTransform;
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	uniform mat3 roughnessMapTransform;
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	uniform mat3 anisotropyMapTransform;
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	uniform mat3 clearcoatMapTransform;
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform mat3 clearcoatNormalMapTransform;
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform mat3 clearcoatRoughnessMapTransform;
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	uniform mat3 sheenColorMapTransform;
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	uniform mat3 sheenRoughnessMapTransform;
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	uniform mat3 iridescenceMapTransform;
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform mat3 iridescenceThicknessMapTransform;
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SPECULARMAP
	uniform mat3 specularMapTransform;
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	uniform mat3 specularColorMapTransform;
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	uniform mat3 specularIntensityMapTransform;
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,Yp=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	vUv = vec3( uv, 1 ).xy;
#endif
#ifdef USE_MAP
	vMapUv = ( mapTransform * vec3( MAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ALPHAMAP
	vAlphaMapUv = ( alphaMapTransform * vec3( ALPHAMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_LIGHTMAP
	vLightMapUv = ( lightMapTransform * vec3( LIGHTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_AOMAP
	vAoMapUv = ( aoMapTransform * vec3( AOMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_BUMPMAP
	vBumpMapUv = ( bumpMapTransform * vec3( BUMPMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_NORMALMAP
	vNormalMapUv = ( normalMapTransform * vec3( NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_DISPLACEMENTMAP
	vDisplacementMapUv = ( displacementMapTransform * vec3( DISPLACEMENTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_EMISSIVEMAP
	vEmissiveMapUv = ( emissiveMapTransform * vec3( EMISSIVEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_METALNESSMAP
	vMetalnessMapUv = ( metalnessMapTransform * vec3( METALNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ROUGHNESSMAP
	vRoughnessMapUv = ( roughnessMapTransform * vec3( ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ANISOTROPYMAP
	vAnisotropyMapUv = ( anisotropyMapTransform * vec3( ANISOTROPYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOATMAP
	vClearcoatMapUv = ( clearcoatMapTransform * vec3( CLEARCOATMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	vClearcoatNormalMapUv = ( clearcoatNormalMapTransform * vec3( CLEARCOAT_NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	vClearcoatRoughnessMapUv = ( clearcoatRoughnessMapTransform * vec3( CLEARCOAT_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCEMAP
	vIridescenceMapUv = ( iridescenceMapTransform * vec3( IRIDESCENCEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	vIridescenceThicknessMapUv = ( iridescenceThicknessMapTransform * vec3( IRIDESCENCE_THICKNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_COLORMAP
	vSheenColorMapUv = ( sheenColorMapTransform * vec3( SHEEN_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	vSheenRoughnessMapUv = ( sheenRoughnessMapTransform * vec3( SHEEN_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULARMAP
	vSpecularMapUv = ( specularMapTransform * vec3( SPECULARMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_COLORMAP
	vSpecularColorMapUv = ( specularColorMapTransform * vec3( SPECULAR_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	vSpecularIntensityMapUv = ( specularIntensityMapTransform * vec3( SPECULAR_INTENSITYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_TRANSMISSIONMAP
	vTransmissionMapUv = ( transmissionMapTransform * vec3( TRANSMISSIONMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_THICKNESSMAP
	vThicknessMapUv = ( thicknessMapTransform * vec3( THICKNESSMAP_UV, 1 ) ).xy;
#endif`,qp=`#if defined( USE_ENVMAP ) || defined( DISTANCE ) || defined ( USE_SHADOWMAP ) || defined ( USE_TRANSMISSION ) || NUM_SPOT_LIGHT_COORDS > 0
	vec4 worldPosition = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING
		worldPosition = batchingMatrix * worldPosition;
	#endif
	#ifdef USE_INSTANCING
		worldPosition = instanceMatrix * worldPosition;
	#endif
	worldPosition = modelMatrix * worldPosition;
#endif`,Zp=`varying vec2 vUv;
uniform mat3 uvTransform;
void main() {
	vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,Jp=`uniform sampler2D t2D;
uniform float backgroundIntensity;
varying vec2 vUv;
void main() {
	vec4 texColor = texture2D( t2D, vUv );
	#ifdef DECODE_VIDEO_TEXTURE
		texColor = vec4( mix( pow( texColor.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), texColor.rgb * 0.0773993808, vec3( lessThanEqual( texColor.rgb, vec3( 0.04045 ) ) ) ), texColor.w );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Kp=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,$p=`#ifdef ENVMAP_TYPE_CUBE
	uniform samplerCube envMap;
#elif defined( ENVMAP_TYPE_CUBE_UV )
	uniform sampler2D envMap;
#endif
uniform float flipEnvMap;
uniform float backgroundBlurriness;
uniform float backgroundIntensity;
varying vec3 vWorldDirection;
#include <cube_uv_reflection_fragment>
void main() {
	#ifdef ENVMAP_TYPE_CUBE
		vec4 texColor = textureCube( envMap, vec3( flipEnvMap * vWorldDirection.x, vWorldDirection.yz ) );
	#elif defined( ENVMAP_TYPE_CUBE_UV )
		vec4 texColor = textureCubeUV( envMap, vWorldDirection, backgroundBlurriness );
	#else
		vec4 texColor = vec4( 0.0, 0.0, 0.0, 1.0 );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,jp=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,Qp=`uniform samplerCube tCube;
uniform float tFlip;
uniform float opacity;
varying vec3 vWorldDirection;
void main() {
	vec4 texColor = textureCube( tCube, vec3( tFlip * vWorldDirection.x, vWorldDirection.yz ) );
	gl_FragColor = texColor;
	gl_FragColor.a *= opacity;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,tm=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
varying vec2 vHighPrecisionZW;
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vHighPrecisionZW = gl_Position.zw;
}`,em=`#if DEPTH_PACKING == 3200
	uniform float opacity;
#endif
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
varying vec2 vHighPrecisionZW;
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#if DEPTH_PACKING == 3200
		diffuseColor.a = opacity;
	#endif
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <logdepthbuf_fragment>
	float fragCoordZ = 0.5 * vHighPrecisionZW[0] / vHighPrecisionZW[1] + 0.5;
	#if DEPTH_PACKING == 3200
		gl_FragColor = vec4( vec3( 1.0 - fragCoordZ ), opacity );
	#elif DEPTH_PACKING == 3201
		gl_FragColor = packDepthToRGBA( fragCoordZ );
	#endif
}`,nm=`#define DISTANCE
varying vec3 vWorldPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <worldpos_vertex>
	#include <clipping_planes_vertex>
	vWorldPosition = worldPosition.xyz;
}`,im=`#define DISTANCE
uniform vec3 referencePosition;
uniform float nearDistance;
uniform float farDistance;
varying vec3 vWorldPosition;
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <clipping_planes_pars_fragment>
void main () {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	float dist = length( vWorldPosition - referencePosition );
	dist = ( dist - nearDistance ) / ( farDistance - nearDistance );
	dist = saturate( dist );
	gl_FragColor = packDepthToRGBA( dist );
}`,sm=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
}`,rm=`uniform sampler2D tEquirect;
varying vec3 vWorldDirection;
#include <common>
void main() {
	vec3 direction = normalize( vWorldDirection );
	vec2 sampleUV = equirectUv( direction );
	gl_FragColor = texture2D( tEquirect, sampleUV );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,om=`uniform float scale;
attribute float lineDistance;
varying float vLineDistance;
#include <common>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	vLineDistance = scale * lineDistance;
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,am=`uniform vec3 diffuse;
uniform float opacity;
uniform float dashSize;
uniform float totalSize;
varying float vLineDistance;
#include <common>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	if ( mod( vLineDistance, totalSize ) > dashSize ) {
		discard;
	}
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,lm=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#if defined ( USE_ENVMAP ) || defined ( USE_SKINNING )
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinbase_vertex>
		#include <skinnormal_vertex>
		#include <defaultnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <fog_vertex>
}`,cm=`uniform vec3 diffuse;
uniform float opacity;
#ifndef FLAT_SHADED
	varying vec3 vNormal;
#endif
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;
	#else
		reflectedLight.indirectDiffuse += vec3( 1.0 );
	#endif
	#include <aomap_fragment>
	reflectedLight.indirectDiffuse *= diffuseColor.rgb;
	vec3 outgoingLight = reflectedLight.indirectDiffuse;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,hm=`#define LAMBERT
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,um=`#define LAMBERT
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_lambert_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_lambert_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,fm=`#define MATCAP
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <displacementmap_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
	vViewPosition = - mvPosition.xyz;
}`,dm=`#define MATCAP
uniform vec3 diffuse;
uniform float opacity;
uniform sampler2D matcap;
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	vec3 viewDir = normalize( vViewPosition );
	vec3 x = normalize( vec3( viewDir.z, 0.0, - viewDir.x ) );
	vec3 y = cross( viewDir, x );
	vec2 uv = vec2( dot( x, normal ), dot( y, normal ) ) * 0.495 + 0.5;
	#ifdef USE_MATCAP
		vec4 matcapColor = texture2D( matcap, uv );
	#else
		vec4 matcapColor = vec4( vec3( mix( 0.2, 0.8, uv.y ) ), 1.0 );
	#endif
	vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,pm=`#define NORMAL
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	vViewPosition = - mvPosition.xyz;
#endif
}`,mm=`#define NORMAL
uniform float opacity;
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <packing>
#include <uv_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 0.0, 0.0, 0.0, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	gl_FragColor = vec4( packNormalToRGB( normal ), diffuseColor.a );
	#ifdef OPAQUE
		gl_FragColor.a = 1.0;
	#endif
}`,gm=`#define PHONG
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,_m=`#define PHONG
uniform vec3 diffuse;
uniform vec3 emissive;
uniform vec3 specular;
uniform float shininess;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_phong_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_phong_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + reflectedLight.directSpecular + reflectedLight.indirectSpecular + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,ym=`#define STANDARD
varying vec3 vViewPosition;
#ifdef USE_TRANSMISSION
	varying vec3 vWorldPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
#ifdef USE_TRANSMISSION
	vWorldPosition = worldPosition.xyz;
#endif
}`,xm=`#define STANDARD
#ifdef PHYSICAL
	#define IOR
	#define USE_SPECULAR
#endif
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float roughness;
uniform float metalness;
uniform float opacity;
#ifdef IOR
	uniform float ior;
#endif
#ifdef USE_SPECULAR
	uniform float specularIntensity;
	uniform vec3 specularColor;
	#ifdef USE_SPECULAR_COLORMAP
		uniform sampler2D specularColorMap;
	#endif
	#ifdef USE_SPECULAR_INTENSITYMAP
		uniform sampler2D specularIntensityMap;
	#endif
#endif
#ifdef USE_CLEARCOAT
	uniform float clearcoat;
	uniform float clearcoatRoughness;
#endif
#ifdef USE_IRIDESCENCE
	uniform float iridescence;
	uniform float iridescenceIOR;
	uniform float iridescenceThicknessMinimum;
	uniform float iridescenceThicknessMaximum;
#endif
#ifdef USE_SHEEN
	uniform vec3 sheenColor;
	uniform float sheenRoughness;
	#ifdef USE_SHEEN_COLORMAP
		uniform sampler2D sheenColorMap;
	#endif
	#ifdef USE_SHEEN_ROUGHNESSMAP
		uniform sampler2D sheenRoughnessMap;
	#endif
#endif
#ifdef USE_ANISOTROPY
	uniform vec2 anisotropyVector;
	#ifdef USE_ANISOTROPYMAP
		uniform sampler2D anisotropyMap;
	#endif
#endif
varying vec3 vViewPosition;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <iridescence_fragment>
#include <cube_uv_reflection_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_physical_pars_fragment>
#include <transmission_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <clearcoat_pars_fragment>
#include <iridescence_pars_fragment>
#include <roughnessmap_pars_fragment>
#include <metalnessmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <roughnessmap_fragment>
	#include <metalnessmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <clearcoat_normal_fragment_begin>
	#include <clearcoat_normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_physical_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 totalDiffuse = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse;
	vec3 totalSpecular = reflectedLight.directSpecular + reflectedLight.indirectSpecular;
	#include <transmission_fragment>
	vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;
	#ifdef USE_SHEEN
		float sheenEnergyComp = 1.0 - 0.157 * max3( material.sheenColor );
		outgoingLight = outgoingLight * sheenEnergyComp + sheenSpecularDirect + sheenSpecularIndirect;
	#endif
	#ifdef USE_CLEARCOAT
		float dotNVcc = saturate( dot( geometryClearcoatNormal, geometryViewDir ) );
		vec3 Fcc = F_Schlick( material.clearcoatF0, material.clearcoatF90, dotNVcc );
		outgoingLight = outgoingLight * ( 1.0 - material.clearcoat * Fcc ) + ( clearcoatSpecularDirect + clearcoatSpecularIndirect ) * material.clearcoat;
	#endif
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,vm=`#define TOON
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,Mm=`#define TOON
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <gradientmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_toon_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_toon_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,Sm=`uniform float size;
uniform float scale;
#include <common>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
#ifdef USE_POINTS_UV
	varying vec2 vUv;
	uniform mat3 uvTransform;
#endif
void main() {
	#ifdef USE_POINTS_UV
		vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	#endif
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	gl_PointSize = size;
	#ifdef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) gl_PointSize *= ( scale / - mvPosition.z );
	#endif
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <fog_vertex>
}`,bm=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <color_pars_fragment>
#include <map_particle_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_particle_fragment>
	#include <color_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,Tm=`#include <common>
#include <batching_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <shadowmap_pars_vertex>
void main() {
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,Em=`uniform vec3 color;
uniform float opacity;
#include <common>
#include <packing>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <logdepthbuf_pars_fragment>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
void main() {
	#include <logdepthbuf_fragment>
	gl_FragColor = vec4( color, opacity * ( 1.0 - getShadowMask() ) );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`,wm=`uniform float rotation;
uniform vec2 center;
#include <common>
#include <uv_pars_vertex>
#include <fog_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	vec4 mvPosition = modelViewMatrix * vec4( 0.0, 0.0, 0.0, 1.0 );
	vec2 scale;
	scale.x = length( vec3( modelMatrix[ 0 ].x, modelMatrix[ 0 ].y, modelMatrix[ 0 ].z ) );
	scale.y = length( vec3( modelMatrix[ 1 ].x, modelMatrix[ 1 ].y, modelMatrix[ 1 ].z ) );
	#ifndef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) scale *= - mvPosition.z;
	#endif
	vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;
	vec2 rotatedPosition;
	rotatedPosition.x = cos( rotation ) * alignedPosition.x - sin( rotation ) * alignedPosition.y;
	rotatedPosition.y = sin( rotation ) * alignedPosition.x + cos( rotation ) * alignedPosition.y;
	mvPosition.xy += rotatedPosition;
	gl_Position = projectionMatrix * mvPosition;
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,Am=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`,oe={alphahash_fragment:Jf,alphahash_pars_fragment:Kf,alphamap_fragment:$f,alphamap_pars_fragment:jf,alphatest_fragment:Qf,alphatest_pars_fragment:td,aomap_fragment:ed,aomap_pars_fragment:nd,batching_pars_vertex:id,batching_vertex:sd,begin_vertex:rd,beginnormal_vertex:od,bsdfs:ad,iridescence_fragment:ld,bumpmap_pars_fragment:cd,clipping_planes_fragment:hd,clipping_planes_pars_fragment:ud,clipping_planes_pars_vertex:fd,clipping_planes_vertex:dd,color_fragment:pd,color_pars_fragment:md,color_pars_vertex:gd,color_vertex:_d,common:yd,cube_uv_reflection_fragment:xd,defaultnormal_vertex:vd,displacementmap_pars_vertex:Md,displacementmap_vertex:Sd,emissivemap_fragment:bd,emissivemap_pars_fragment:Td,colorspace_fragment:Ed,colorspace_pars_fragment:wd,envmap_fragment:Ad,envmap_common_pars_fragment:Pd,envmap_pars_fragment:Cd,envmap_pars_vertex:Id,envmap_physical_pars_fragment:Hd,envmap_vertex:Rd,fog_vertex:Ld,fog_pars_vertex:Dd,fog_fragment:Nd,fog_pars_fragment:Od,gradientmap_pars_fragment:Ud,lightmap_fragment:Fd,lightmap_pars_fragment:Bd,lights_lambert_fragment:zd,lights_lambert_pars_fragment:kd,lights_pars_begin:Vd,lights_toon_fragment:Gd,lights_toon_pars_fragment:Xd,lights_phong_fragment:Wd,lights_phong_pars_fragment:Yd,lights_physical_fragment:qd,lights_physical_pars_fragment:Zd,lights_fragment_begin:Jd,lights_fragment_maps:Kd,lights_fragment_end:$d,logdepthbuf_fragment:jd,logdepthbuf_pars_fragment:Qd,logdepthbuf_pars_vertex:tp,logdepthbuf_vertex:ep,map_fragment:np,map_pars_fragment:ip,map_particle_fragment:sp,map_particle_pars_fragment:rp,metalnessmap_fragment:op,metalnessmap_pars_fragment:ap,morphcolor_vertex:lp,morphnormal_vertex:cp,morphtarget_pars_vertex:hp,morphtarget_vertex:up,normal_fragment_begin:fp,normal_fragment_maps:dp,normal_pars_fragment:pp,normal_pars_vertex:mp,normal_vertex:gp,normalmap_pars_fragment:_p,clearcoat_normal_fragment_begin:yp,clearcoat_normal_fragment_maps:xp,clearcoat_pars_fragment:vp,iridescence_pars_fragment:Mp,opaque_fragment:Sp,packing:bp,premultiplied_alpha_fragment:Tp,project_vertex:Ep,dithering_fragment:wp,dithering_pars_fragment:Ap,roughnessmap_fragment:Pp,roughnessmap_pars_fragment:Cp,shadowmap_pars_fragment:Ip,shadowmap_pars_vertex:Rp,shadowmap_vertex:Lp,shadowmask_pars_fragment:Dp,skinbase_vertex:Np,skinning_pars_vertex:Op,skinning_vertex:Up,skinnormal_vertex:Fp,specularmap_fragment:Bp,specularmap_pars_fragment:zp,tonemapping_fragment:kp,tonemapping_pars_fragment:Vp,transmission_fragment:Hp,transmission_pars_fragment:Gp,uv_pars_fragment:Xp,uv_pars_vertex:Wp,uv_vertex:Yp,worldpos_vertex:qp,background_vert:Zp,background_frag:Jp,backgroundCube_vert:Kp,backgroundCube_frag:$p,cube_vert:jp,cube_frag:Qp,depth_vert:tm,depth_frag:em,distanceRGBA_vert:nm,distanceRGBA_frag:im,equirect_vert:sm,equirect_frag:rm,linedashed_vert:om,linedashed_frag:am,meshbasic_vert:lm,meshbasic_frag:cm,meshlambert_vert:hm,meshlambert_frag:um,meshmatcap_vert:fm,meshmatcap_frag:dm,meshnormal_vert:pm,meshnormal_frag:mm,meshphong_vert:gm,meshphong_frag:_m,meshphysical_vert:ym,meshphysical_frag:xm,meshtoon_vert:vm,meshtoon_frag:Mm,points_vert:Sm,points_frag:bm,shadow_vert:Tm,shadow_frag:Em,sprite_vert:wm,sprite_frag:Am},Rt={common:{diffuse:{value:new ie(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new ce},alphaMap:{value:null},alphaMapTransform:{value:new ce},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new ce}},envmap:{envMap:{value:null},flipEnvMap:{value:-1},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new ce}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new ce}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new ce},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new ce},normalScale:{value:new bt(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new ce},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new ce}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new ce}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new ce}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new ie(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMap:{value:[]},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotShadowMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMap:{value:[]},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null}},points:{diffuse:{value:new ie(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new ce},alphaTest:{value:0},uvTransform:{value:new ce}},sprite:{diffuse:{value:new ie(16777215)},opacity:{value:1},center:{value:new bt(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new ce},alphaMap:{value:null},alphaMapTransform:{value:new ce},alphaTest:{value:0}}},En={basic:{uniforms:Je([Rt.common,Rt.specularmap,Rt.envmap,Rt.aomap,Rt.lightmap,Rt.fog]),vertexShader:oe.meshbasic_vert,fragmentShader:oe.meshbasic_frag},lambert:{uniforms:Je([Rt.common,Rt.specularmap,Rt.envmap,Rt.aomap,Rt.lightmap,Rt.emissivemap,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,Rt.fog,Rt.lights,{emissive:{value:new ie(0)}}]),vertexShader:oe.meshlambert_vert,fragmentShader:oe.meshlambert_frag},phong:{uniforms:Je([Rt.common,Rt.specularmap,Rt.envmap,Rt.aomap,Rt.lightmap,Rt.emissivemap,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,Rt.fog,Rt.lights,{emissive:{value:new ie(0)},specular:{value:new ie(1118481)},shininess:{value:30}}]),vertexShader:oe.meshphong_vert,fragmentShader:oe.meshphong_frag},standard:{uniforms:Je([Rt.common,Rt.envmap,Rt.aomap,Rt.lightmap,Rt.emissivemap,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,Rt.roughnessmap,Rt.metalnessmap,Rt.fog,Rt.lights,{emissive:{value:new ie(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:oe.meshphysical_vert,fragmentShader:oe.meshphysical_frag},toon:{uniforms:Je([Rt.common,Rt.aomap,Rt.lightmap,Rt.emissivemap,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,Rt.gradientmap,Rt.fog,Rt.lights,{emissive:{value:new ie(0)}}]),vertexShader:oe.meshtoon_vert,fragmentShader:oe.meshtoon_frag},matcap:{uniforms:Je([Rt.common,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,Rt.fog,{matcap:{value:null}}]),vertexShader:oe.meshmatcap_vert,fragmentShader:oe.meshmatcap_frag},points:{uniforms:Je([Rt.points,Rt.fog]),vertexShader:oe.points_vert,fragmentShader:oe.points_frag},dashed:{uniforms:Je([Rt.common,Rt.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:oe.linedashed_vert,fragmentShader:oe.linedashed_frag},depth:{uniforms:Je([Rt.common,Rt.displacementmap]),vertexShader:oe.depth_vert,fragmentShader:oe.depth_frag},normal:{uniforms:Je([Rt.common,Rt.bumpmap,Rt.normalmap,Rt.displacementmap,{opacity:{value:1}}]),vertexShader:oe.meshnormal_vert,fragmentShader:oe.meshnormal_frag},sprite:{uniforms:Je([Rt.sprite,Rt.fog]),vertexShader:oe.sprite_vert,fragmentShader:oe.sprite_frag},background:{uniforms:{uvTransform:{value:new ce},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:oe.background_vert,fragmentShader:oe.background_frag},backgroundCube:{uniforms:{envMap:{value:null},flipEnvMap:{value:-1},backgroundBlurriness:{value:0},backgroundIntensity:{value:1}},vertexShader:oe.backgroundCube_vert,fragmentShader:oe.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:oe.cube_vert,fragmentShader:oe.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:oe.equirect_vert,fragmentShader:oe.equirect_frag},distanceRGBA:{uniforms:Je([Rt.common,Rt.displacementmap,{referencePosition:{value:new Y},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:oe.distanceRGBA_vert,fragmentShader:oe.distanceRGBA_frag},shadow:{uniforms:Je([Rt.lights,Rt.fog,{color:{value:new ie(0)},opacity:{value:1}}]),vertexShader:oe.shadow_vert,fragmentShader:oe.shadow_frag}};En.physical={uniforms:Je([En.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new ce},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new ce},clearcoatNormalScale:{value:new bt(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new ce},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new ce},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new ce},sheen:{value:0},sheenColor:{value:new ie(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new ce},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new ce},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new ce},transmissionSamplerSize:{value:new bt},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new ce},attenuationDistance:{value:0},attenuationColor:{value:new ie(0)},specularColor:{value:new ie(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new ce},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new ce},anisotropyVector:{value:new bt},anisotropyMap:{value:null},anisotropyMapTransform:{value:new ce}}]),vertexShader:oe.meshphysical_vert,fragmentShader:oe.meshphysical_frag};var br={r:0,b:0,g:0};function Pm(n,t,e,i,r,o,c){let l=new ie(0),u=o===!0?0:1,f,p,m=null,_=0,v=null;function M(y,x){let L=!1,S=x.isScene===!0?x.background:null;S&&S.isTexture&&(S=(x.backgroundBlurriness>0?e:t).get(S)),S===null?T(l,u):S&&S.isColor&&(T(S,1),L=!0);let I=n.xr.getEnvironmentBlendMode();I==="additive"?i.buffers.color.setClear(0,0,0,1,c):I==="alpha-blend"&&i.buffers.color.setClear(0,0,0,0,c),(n.autoClear||L)&&n.clear(n.autoClearColor,n.autoClearDepth,n.autoClearStencil),S&&(S.isCubeTexture||S.mapping===uo)?(p===void 0&&(p=new Ae(new Bs(1,1,1),new An({name:"BackgroundCubeMaterial",uniforms:us(En.backgroundCube.uniforms),vertexShader:En.backgroundCube.vertexShader,fragmentShader:En.backgroundCube.fragmentShader,side:nn,depthTest:!1,depthWrite:!1,fog:!1})),p.geometry.deleteAttribute("normal"),p.geometry.deleteAttribute("uv"),p.onBeforeRender=function(H,F,B){this.matrixWorld.copyPosition(B.matrixWorld)},Object.defineProperty(p.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),r.update(p)),p.material.uniforms.envMap.value=S,p.material.uniforms.flipEnvMap.value=S.isCubeTexture&&S.isRenderTargetTexture===!1?-1:1,p.material.uniforms.backgroundBlurriness.value=x.backgroundBlurriness,p.material.uniforms.backgroundIntensity.value=x.backgroundIntensity,p.material.toneMapped=me.getTransfer(S.colorSpace)!==xe,(m!==S||_!==S.version||v!==n.toneMapping)&&(p.material.needsUpdate=!0,m=S,_=S.version,v=n.toneMapping),p.layers.enableAll(),y.unshift(p,p.geometry,p.material,0,0,null)):S&&S.isTexture&&(f===void 0&&(f=new Ae(new Jr(2,2),new An({name:"BackgroundMaterial",uniforms:us(En.background.uniforms),vertexShader:En.background.vertexShader,fragmentShader:En.background.fragmentShader,side:ei,depthTest:!1,depthWrite:!1,fog:!1})),f.geometry.deleteAttribute("normal"),Object.defineProperty(f.material,"map",{get:function(){return this.uniforms.t2D.value}}),r.update(f)),f.material.uniforms.t2D.value=S,f.material.uniforms.backgroundIntensity.value=x.backgroundIntensity,f.material.toneMapped=me.getTransfer(S.colorSpace)!==xe,S.matrixAutoUpdate===!0&&S.updateMatrix(),f.material.uniforms.uvTransform.value.copy(S.matrix),(m!==S||_!==S.version||v!==n.toneMapping)&&(f.material.needsUpdate=!0,m=S,_=S.version,v=n.toneMapping),f.layers.enableAll(),y.unshift(f,f.geometry,f.material,0,0,null))}function T(y,x){y.getRGB(br,xh(n)),i.buffers.color.setClear(br.r,br.g,br.b,x,c)}return{getClearColor:function(){return l},setClearColor:function(y,x=1){l.set(y),u=x,T(l,u)},getClearAlpha:function(){return u},setClearAlpha:function(y){u=y,T(l,u)},render:M}}function Cm(n,t,e,i){let r=n.getParameter(n.MAX_VERTEX_ATTRIBS),o=i.isWebGL2?null:t.get("OES_vertex_array_object"),c=i.isWebGL2||o!==null,l={},u=y(null),f=u,p=!1;function m(U,O,q,N,P){let W=!1;if(c){let Z=T(N,q,O);f!==Z&&(f=Z,v(f.object)),W=x(U,N,q,P),W&&L(U,N,q,P)}else{let Z=O.wireframe===!0;(f.geometry!==N.id||f.program!==q.id||f.wireframe!==Z)&&(f.geometry=N.id,f.program=q.id,f.wireframe=Z,W=!0)}P!==null&&e.update(P,n.ELEMENT_ARRAY_BUFFER),(W||p)&&(p=!1,et(U,O,q,N),P!==null&&n.bindBuffer(n.ELEMENT_ARRAY_BUFFER,e.get(P).buffer))}function _(){return i.isWebGL2?n.createVertexArray():o.createVertexArrayOES()}function v(U){return i.isWebGL2?n.bindVertexArray(U):o.bindVertexArrayOES(U)}function M(U){return i.isWebGL2?n.deleteVertexArray(U):o.deleteVertexArrayOES(U)}function T(U,O,q){let N=q.wireframe===!0,P=l[U.id];P===void 0&&(P={},l[U.id]=P);let W=P[O.id];W===void 0&&(W={},P[O.id]=W);let Z=W[N];return Z===void 0&&(Z=y(_()),W[N]=Z),Z}function y(U){let O=[],q=[],N=[];for(let P=0;P<r;P++)O[P]=0,q[P]=0,N[P]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:O,enabledAttributes:q,attributeDivisors:N,object:U,attributes:{},index:null}}function x(U,O,q,N){let P=f.attributes,W=O.attributes,Z=0,K=q.getAttributes();for(let $ in K)if(K[$].location>=0){let nt=P[$],dt=W[$];if(dt===void 0&&($==="instanceMatrix"&&U.instanceMatrix&&(dt=U.instanceMatrix),$==="instanceColor"&&U.instanceColor&&(dt=U.instanceColor)),nt===void 0||nt.attribute!==dt||dt&&nt.data!==dt.data)return!0;Z++}return f.attributesNum!==Z||f.index!==N}function L(U,O,q,N){let P={},W=O.attributes,Z=0,K=q.getAttributes();for(let $ in K)if(K[$].location>=0){let nt=W[$];nt===void 0&&($==="instanceMatrix"&&U.instanceMatrix&&(nt=U.instanceMatrix),$==="instanceColor"&&U.instanceColor&&(nt=U.instanceColor));let dt={};dt.attribute=nt,nt&&nt.data&&(dt.data=nt.data),P[$]=dt,Z++}f.attributes=P,f.attributesNum=Z,f.index=N}function S(){let U=f.newAttributes;for(let O=0,q=U.length;O<q;O++)U[O]=0}function I(U){H(U,0)}function H(U,O){let q=f.newAttributes,N=f.enabledAttributes,P=f.attributeDivisors;q[U]=1,N[U]===0&&(n.enableVertexAttribArray(U),N[U]=1),P[U]!==O&&((i.isWebGL2?n:t.get("ANGLE_instanced_arrays"))[i.isWebGL2?"vertexAttribDivisor":"vertexAttribDivisorANGLE"](U,O),P[U]=O)}function F(){let U=f.newAttributes,O=f.enabledAttributes;for(let q=0,N=O.length;q<N;q++)O[q]!==U[q]&&(n.disableVertexAttribArray(q),O[q]=0)}function B(U,O,q,N,P,W,Z){Z===!0?n.vertexAttribIPointer(U,O,q,P,W):n.vertexAttribPointer(U,O,q,N,P,W)}function et(U,O,q,N){if(i.isWebGL2===!1&&(U.isInstancedMesh||N.isInstancedBufferGeometry)&&t.get("ANGLE_instanced_arrays")===null)return;S();let P=N.attributes,W=q.getAttributes(),Z=O.defaultAttributeValues;for(let K in W){let $=W[K];if($.location>=0){let Tt=P[K];if(Tt===void 0&&(K==="instanceMatrix"&&U.instanceMatrix&&(Tt=U.instanceMatrix),K==="instanceColor"&&U.instanceColor&&(Tt=U.instanceColor)),Tt!==void 0){let nt=Tt.normalized,dt=Tt.itemSize,mt=e.get(Tt);if(mt===void 0)continue;let At=mt.buffer,Pt=mt.type,wt=mt.bytesPerElement,kt=i.isWebGL2===!0&&(Pt===n.INT||Pt===n.UNSIGNED_INT||Tt.gpuType===rh);if(Tt.isInterleavedBufferAttribute){let Ut=Tt.data,k=Ut.stride,St=Tt.offset;if(Ut.isInstancedInterleavedBuffer){for(let ct=0;ct<$.locationSize;ct++)H($.location+ct,Ut.meshPerAttribute);U.isInstancedMesh!==!0&&N._maxInstanceCount===void 0&&(N._maxInstanceCount=Ut.meshPerAttribute*Ut.count)}else for(let ct=0;ct<$.locationSize;ct++)I($.location+ct);n.bindBuffer(n.ARRAY_BUFFER,At);for(let ct=0;ct<$.locationSize;ct++)B($.location+ct,dt/$.locationSize,Pt,nt,k*wt,(St+dt/$.locationSize*ct)*wt,kt)}else{if(Tt.isInstancedBufferAttribute){for(let Ut=0;Ut<$.locationSize;Ut++)H($.location+Ut,Tt.meshPerAttribute);U.isInstancedMesh!==!0&&N._maxInstanceCount===void 0&&(N._maxInstanceCount=Tt.meshPerAttribute*Tt.count)}else for(let Ut=0;Ut<$.locationSize;Ut++)I($.location+Ut);n.bindBuffer(n.ARRAY_BUFFER,At);for(let Ut=0;Ut<$.locationSize;Ut++)B($.location+Ut,dt/$.locationSize,Pt,nt,dt*wt,dt/$.locationSize*Ut*wt,kt)}}else if(Z!==void 0){let nt=Z[K];if(nt!==void 0)switch(nt.length){case 2:n.vertexAttrib2fv($.location,nt);break;case 3:n.vertexAttrib3fv($.location,nt);break;case 4:n.vertexAttrib4fv($.location,nt);break;default:n.vertexAttrib1fv($.location,nt)}}}}F()}function ft(){J();for(let U in l){let O=l[U];for(let q in O){let N=O[q];for(let P in N)M(N[P].object),delete N[P];delete O[q]}delete l[U]}}function E(U){if(l[U.id]===void 0)return;let O=l[U.id];for(let q in O){let N=O[q];for(let P in N)M(N[P].object),delete N[P];delete O[q]}delete l[U.id]}function w(U){for(let O in l){let q=l[O];if(q[U.id]===void 0)continue;let N=q[U.id];for(let P in N)M(N[P].object),delete N[P];delete q[U.id]}}function J(){j(),p=!0,f!==u&&(f=u,v(f.object))}function j(){u.geometry=null,u.program=null,u.wireframe=!1}return{setup:m,reset:J,resetDefaultState:j,dispose:ft,releaseStatesOfGeometry:E,releaseStatesOfProgram:w,initAttributes:S,enableAttribute:I,disableUnusedAttributes:F}}function Im(n,t,e,i){let r=i.isWebGL2,o;function c(p){o=p}function l(p,m){n.drawArrays(o,p,m),e.update(m,o,1)}function u(p,m,_){if(_===0)return;let v,M;if(r)v=n,M="drawArraysInstanced";else if(v=t.get("ANGLE_instanced_arrays"),M="drawArraysInstancedANGLE",v===null){console.error("THREE.WebGLBufferRenderer: using THREE.InstancedBufferGeometry but hardware does not support extension ANGLE_instanced_arrays.");return}v[M](o,p,m,_),e.update(m,o,_)}function f(p,m,_){if(_===0)return;let v=t.get("WEBGL_multi_draw");if(v===null)for(let M=0;M<_;M++)this.render(p[M],m[M]);else{v.multiDrawArraysWEBGL(o,p,0,m,0,_);let M=0;for(let T=0;T<_;T++)M+=m[T];e.update(M,o,1)}}this.setMode=c,this.render=l,this.renderInstances=u,this.renderMultiDraw=f}function Rm(n,t,e){let i;function r(){if(i!==void 0)return i;if(t.has("EXT_texture_filter_anisotropic")===!0){let B=t.get("EXT_texture_filter_anisotropic");i=n.getParameter(B.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else i=0;return i}function o(B){if(B==="highp"){if(n.getShaderPrecisionFormat(n.VERTEX_SHADER,n.HIGH_FLOAT).precision>0&&n.getShaderPrecisionFormat(n.FRAGMENT_SHADER,n.HIGH_FLOAT).precision>0)return"highp";B="mediump"}return B==="mediump"&&n.getShaderPrecisionFormat(n.VERTEX_SHADER,n.MEDIUM_FLOAT).precision>0&&n.getShaderPrecisionFormat(n.FRAGMENT_SHADER,n.MEDIUM_FLOAT).precision>0?"mediump":"lowp"}let c=typeof WebGL2RenderingContext<"u"&&n.constructor.name==="WebGL2RenderingContext",l=e.precision!==void 0?e.precision:"highp",u=o(l);u!==l&&(console.warn("THREE.WebGLRenderer:",l,"not supported, using",u,"instead."),l=u);let f=c||t.has("WEBGL_draw_buffers"),p=e.logarithmicDepthBuffer===!0,m=n.getParameter(n.MAX_TEXTURE_IMAGE_UNITS),_=n.getParameter(n.MAX_VERTEX_TEXTURE_IMAGE_UNITS),v=n.getParameter(n.MAX_TEXTURE_SIZE),M=n.getParameter(n.MAX_CUBE_MAP_TEXTURE_SIZE),T=n.getParameter(n.MAX_VERTEX_ATTRIBS),y=n.getParameter(n.MAX_VERTEX_UNIFORM_VECTORS),x=n.getParameter(n.MAX_VARYING_VECTORS),L=n.getParameter(n.MAX_FRAGMENT_UNIFORM_VECTORS),S=_>0,I=c||t.has("OES_texture_float"),H=S&&I,F=c?n.getParameter(n.MAX_SAMPLES):0;return{isWebGL2:c,drawBuffers:f,getMaxAnisotropy:r,getMaxPrecision:o,precision:l,logarithmicDepthBuffer:p,maxTextures:m,maxVertexTextures:_,maxTextureSize:v,maxCubemapSize:M,maxAttributes:T,maxVertexUniforms:y,maxVaryings:x,maxFragmentUniforms:L,vertexTextures:S,floatFragmentTextures:I,floatVertexTextures:H,maxSamples:F}}function Lm(n){let t=this,e=null,i=0,r=!1,o=!1,c=new an,l=new ce,u={value:null,needsUpdate:!1};this.uniform=u,this.numPlanes=0,this.numIntersection=0,this.init=function(m,_){let v=m.length!==0||_||i!==0||r;return r=_,i=m.length,v},this.beginShadows=function(){o=!0,p(null)},this.endShadows=function(){o=!1},this.setGlobalState=function(m,_){e=p(m,_,0)},this.setState=function(m,_,v){let M=m.clippingPlanes,T=m.clipIntersection,y=m.clipShadows,x=n.get(m);if(!r||M===null||M.length===0||o&&!y)o?p(null):f();else{let L=o?0:i,S=L*4,I=x.clippingState||null;u.value=I,I=p(M,_,S,v);for(let H=0;H!==S;++H)I[H]=e[H];x.clippingState=I,this.numIntersection=T?this.numPlanes:0,this.numPlanes+=L}};function f(){u.value!==e&&(u.value=e,u.needsUpdate=i>0),t.numPlanes=i,t.numIntersection=0}function p(m,_,v,M){let T=m!==null?m.length:0,y=null;if(T!==0){if(y=u.value,M!==!0||y===null){let x=v+T*4,L=_.matrixWorldInverse;l.getNormalMatrix(L),(y===null||y.length<x)&&(y=new Float32Array(x));for(let S=0,I=v;S!==T;++S,I+=4)c.copy(m[S]).applyMatrix4(L,l),c.normal.toArray(y,I),y[I+3]=c.constant}u.value=y,u.needsUpdate=!0}return t.numPlanes=T,t.numIntersection=0,y}}function Dm(n){let t=new WeakMap;function e(c,l){return l===ha?c.mapping=os:l===ua&&(c.mapping=as),c}function i(c){if(c&&c.isTexture){let l=c.mapping;if(l===ha||l===ua)if(t.has(c)){let u=t.get(c).texture;return e(u,c.mapping)}else{let u=c.image;if(u&&u.height>0){let f=new xa(u.height);return f.fromEquirectangularTexture(n,c),t.set(c,f),c.addEventListener("dispose",r),e(f.texture,c.mapping)}else return null}}return c}function r(c){let l=c.target;l.removeEventListener("dispose",r);let u=t.get(l);u!==void 0&&(t.delete(l),u.dispose())}function o(){t=new WeakMap}return{get:i,dispose:o}}var Kr=class extends qr{constructor(t=-1,e=1,i=1,r=-1,o=.1,c=2e3){super(),this.isOrthographicCamera=!0,this.type="OrthographicCamera",this.zoom=1,this.view=null,this.left=t,this.right=e,this.top=i,this.bottom=r,this.near=o,this.far=c,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.left=t.left,this.right=t.right,this.top=t.top,this.bottom=t.bottom,this.near=t.near,this.far=t.far,this.zoom=t.zoom,this.view=t.view===null?null:Object.assign({},t.view),this}setViewOffset(t,e,i,r,o,c){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=i,this.view.offsetY=r,this.view.width=o,this.view.height=c,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=(this.right-this.left)/(2*this.zoom),e=(this.top-this.bottom)/(2*this.zoom),i=(this.right+this.left)/2,r=(this.top+this.bottom)/2,o=i-t,c=i+t,l=r+e,u=r-e;if(this.view!==null&&this.view.enabled){let f=(this.right-this.left)/this.view.fullWidth/this.zoom,p=(this.top-this.bottom)/this.view.fullHeight/this.zoom;o+=f*this.view.offsetX,c=o+f*this.view.width,l-=p*this.view.offsetY,u=l-p*this.view.height}this.projectionMatrix.makeOrthographic(o,c,l,u,this.near,this.far,this.coordinateSystem),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.zoom=this.zoom,e.object.left=this.left,e.object.right=this.right,e.object.top=this.top,e.object.bottom=this.bottom,e.object.near=this.near,e.object.far=this.far,this.view!==null&&(e.object.view=Object.assign({},this.view)),e}},ji=4,bc=[.125,.215,.35,.446,.526,.582],pi=20,$o=new Kr,Tc=new ie,jo=null,Qo=0,ta=0,fi=(1+Math.sqrt(5))/2,Ki=1/fi,Ec=[new Y(1,1,1),new Y(-1,1,1),new Y(1,1,-1),new Y(-1,1,-1),new Y(0,fi,Ki),new Y(0,fi,-Ki),new Y(Ki,0,fi),new Y(-Ki,0,fi),new Y(fi,Ki,0),new Y(-fi,Ki,0)],$r=class{constructor(t){this._renderer=t,this._pingPongRenderTarget=null,this._lodMax=0,this._cubeSize=0,this._lodPlanes=[],this._sizeLods=[],this._sigmas=[],this._blurMaterial=null,this._cubemapMaterial=null,this._equirectMaterial=null,this._compileMaterial(this._blurMaterial)}fromScene(t,e=0,i=.1,r=100){jo=this._renderer.getRenderTarget(),Qo=this._renderer.getActiveCubeFace(),ta=this._renderer.getActiveMipmapLevel(),this._setSize(256);let o=this._allocateTargets();return o.depthBuffer=!0,this._sceneToCubeUV(t,i,r,o),e>0&&this._blur(o,0,0,e),this._applyPMREM(o),this._cleanup(o),o}fromEquirectangular(t,e=null){return this._fromTexture(t,e)}fromCubemap(t,e=null){return this._fromTexture(t,e)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=Pc(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=Ac(),this._compileMaterial(this._equirectMaterial))}dispose(){this._dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose()}_setSize(t){this._lodMax=Math.floor(Math.log2(t)),this._cubeSize=Math.pow(2,this._lodMax)}_dispose(){this._blurMaterial!==null&&this._blurMaterial.dispose(),this._pingPongRenderTarget!==null&&this._pingPongRenderTarget.dispose();for(let t=0;t<this._lodPlanes.length;t++)this._lodPlanes[t].dispose()}_cleanup(t){this._renderer.setRenderTarget(jo,Qo,ta),t.scissorTest=!1,Tr(t,0,0,t.width,t.height)}_fromTexture(t,e){t.mapping===os||t.mapping===as?this._setSize(t.image.length===0?16:t.image[0].width||t.image[0].image.width):this._setSize(t.image.width/4),jo=this._renderer.getRenderTarget(),Qo=this._renderer.getActiveCubeFace(),ta=this._renderer.getActiveMipmapLevel();let i=e||this._allocateTargets();return this._textureToCubeUV(t,i),this._applyPMREM(i),this._cleanup(i),i}_allocateTargets(){let t=3*Math.max(this._cubeSize,112),e=4*this._cubeSize,i={magFilter:en,minFilter:en,generateMipmaps:!1,type:Os,format:xn,colorSpace:Hn,depthBuffer:!1},r=wc(t,e,i);if(this._pingPongRenderTarget===null||this._pingPongRenderTarget.width!==t||this._pingPongRenderTarget.height!==e){this._pingPongRenderTarget!==null&&this._dispose(),this._pingPongRenderTarget=wc(t,e,i);let{_lodMax:o}=this;({sizeLods:this._sizeLods,lodPlanes:this._lodPlanes,sigmas:this._sigmas}=Nm(o)),this._blurMaterial=Om(o,t,e)}return r}_compileMaterial(t){let e=new Ae(this._lodPlanes[0],t);this._renderer.compile(e,$o)}_sceneToCubeUV(t,e,i,r){let l=new $e(90,1,e,i),u=[1,-1,1,1,1,1],f=[1,1,1,-1,-1,-1],p=this._renderer,m=p.autoClear,_=p.toneMapping;p.getClearColor(Tc),p.toneMapping=Qn,p.autoClear=!1;let v=new hs({name:"PMREM.Background",side:nn,depthWrite:!1,depthTest:!1}),M=new Ae(new Bs,v),T=!1,y=t.background;y?y.isColor&&(v.color.copy(y),t.background=null,T=!0):(v.color.copy(Tc),T=!0);for(let x=0;x<6;x++){let L=x%3;L===0?(l.up.set(0,u[x],0),l.lookAt(f[x],0,0)):L===1?(l.up.set(0,0,u[x]),l.lookAt(0,f[x],0)):(l.up.set(0,u[x],0),l.lookAt(0,0,f[x]));let S=this._cubeSize;Tr(r,L*S,x>2?S:0,S,S),p.setRenderTarget(r),T&&p.render(M,l),p.render(t,l)}M.geometry.dispose(),M.material.dispose(),p.toneMapping=_,p.autoClear=m,t.background=y}_textureToCubeUV(t,e){let i=this._renderer,r=t.mapping===os||t.mapping===as;r?(this._cubemapMaterial===null&&(this._cubemapMaterial=Pc()),this._cubemapMaterial.uniforms.flipEnvMap.value=t.isRenderTargetTexture===!1?-1:1):this._equirectMaterial===null&&(this._equirectMaterial=Ac());let o=r?this._cubemapMaterial:this._equirectMaterial,c=new Ae(this._lodPlanes[0],o),l=o.uniforms;l.envMap.value=t;let u=this._cubeSize;Tr(e,0,0,3*u,2*u),i.setRenderTarget(e),i.render(c,$o)}_applyPMREM(t){let e=this._renderer,i=e.autoClear;e.autoClear=!1;for(let r=1;r<this._lodPlanes.length;r++){let o=Math.sqrt(this._sigmas[r]*this._sigmas[r]-this._sigmas[r-1]*this._sigmas[r-1]),c=Ec[(r-1)%Ec.length];this._blur(t,r-1,r,o,c)}e.autoClear=i}_blur(t,e,i,r,o){let c=this._pingPongRenderTarget;this._halfBlur(t,c,e,i,r,"latitudinal",o),this._halfBlur(c,t,i,i,r,"longitudinal",o)}_halfBlur(t,e,i,r,o,c,l){let u=this._renderer,f=this._blurMaterial;c!=="latitudinal"&&c!=="longitudinal"&&console.error("blur direction must be either latitudinal or longitudinal!");let p=3,m=new Ae(this._lodPlanes[r],f),_=f.uniforms,v=this._sizeLods[i]-1,M=isFinite(o)?Math.PI/(2*v):2*Math.PI/(2*pi-1),T=o/M,y=isFinite(o)?1+Math.floor(p*T):pi;y>pi&&console.warn(`sigmaRadians, ${o}, is too large and will clip, as it requested ${y} samples when the maximum is set to ${pi}`);let x=[],L=0;for(let B=0;B<pi;++B){let et=B/T,ft=Math.exp(-et*et/2);x.push(ft),B===0?L+=ft:B<y&&(L+=2*ft)}for(let B=0;B<x.length;B++)x[B]=x[B]/L;_.envMap.value=t.texture,_.samples.value=y,_.weights.value=x,_.latitudinal.value=c==="latitudinal",l&&(_.poleAxis.value=l);let{_lodMax:S}=this;_.dTheta.value=M,_.mipInt.value=S-i;let I=this._sizeLods[r],H=3*I*(r>S-ji?r-S+ji:0),F=4*(this._cubeSize-I);Tr(e,H,F,3*I,2*I),u.setRenderTarget(e),u.render(m,$o)}};function Nm(n){let t=[],e=[],i=[],r=n,o=n-ji+1+bc.length;for(let c=0;c<o;c++){let l=Math.pow(2,r);e.push(l);let u=1/l;c>n-ji?u=bc[c-n+ji-1]:c===0&&(u=0),i.push(u);let f=1/(l-2),p=-f,m=1+f,_=[p,p,m,p,m,m,p,p,m,m,p,m],v=6,M=6,T=3,y=2,x=1,L=new Float32Array(T*M*v),S=new Float32Array(y*M*v),I=new Float32Array(x*M*v);for(let F=0;F<v;F++){let B=F%3*2/3-1,et=F>2?0:-1,ft=[B,et,0,B+2/3,et,0,B+2/3,et+1,0,B,et,0,B+2/3,et+1,0,B,et+1,0];L.set(ft,T*M*F),S.set(_,y*M*F);let E=[F,F,F,F,F,F];I.set(E,x*M*F)}let H=new Ie;H.setAttribute("position",new we(L,T)),H.setAttribute("uv",new we(S,y)),H.setAttribute("faceIndex",new we(I,x)),t.push(H),r>ji&&r--}return{lodPlanes:t,sizeLods:e,sigmas:i}}function wc(n,t,e){let i=new Gn(n,t,e);return i.texture.mapping=uo,i.texture.name="PMREM.cubeUv",i.scissorTest=!0,i}function Tr(n,t,e,i,r){n.viewport.set(t,e,i,r),n.scissor.set(t,e,i,r)}function Om(n,t,e){let i=new Float32Array(pi),r=new Y(0,1,0);return new An({name:"SphericalGaussianBlur",defines:{n:pi,CUBEUV_TEXEL_WIDTH:1/t,CUBEUV_TEXEL_HEIGHT:1/e,CUBEUV_MAX_MIP:`${n}.0`},uniforms:{envMap:{value:null},samples:{value:1},weights:{value:i},latitudinal:{value:!1},dTheta:{value:0},mipInt:{value:0},poleAxis:{value:r}},vertexShader:il(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;
			uniform int samples;
			uniform float weights[ n ];
			uniform bool latitudinal;
			uniform float dTheta;
			uniform float mipInt;
			uniform vec3 poleAxis;

			#define ENVMAP_TYPE_CUBE_UV
			#include <cube_uv_reflection_fragment>

			vec3 getSample( float theta, vec3 axis ) {

				float cosTheta = cos( theta );
				// Rodrigues' axis-angle rotation
				vec3 sampleDirection = vOutputDirection * cosTheta
					+ cross( axis, vOutputDirection ) * sin( theta )
					+ axis * dot( axis, vOutputDirection ) * ( 1.0 - cosTheta );

				return bilinearCubeUV( envMap, sampleDirection, mipInt );

			}

			void main() {

				vec3 axis = latitudinal ? poleAxis : cross( poleAxis, vOutputDirection );

				if ( all( equal( axis, vec3( 0.0 ) ) ) ) {

					axis = vec3( vOutputDirection.z, 0.0, - vOutputDirection.x );

				}

				axis = normalize( axis );

				gl_FragColor = vec4( 0.0, 0.0, 0.0, 1.0 );
				gl_FragColor.rgb += weights[ 0 ] * getSample( 0.0, axis );

				for ( int i = 1; i < n; i++ ) {

					if ( i >= samples ) {

						break;

					}

					float theta = dTheta * float( i );
					gl_FragColor.rgb += weights[ i ] * getSample( -1.0 * theta, axis );
					gl_FragColor.rgb += weights[ i ] * getSample( theta, axis );

				}

			}
		`,blending:jn,depthTest:!1,depthWrite:!1})}function Ac(){return new An({name:"EquirectangularToCubeUV",uniforms:{envMap:{value:null}},vertexShader:il(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;

			#include <common>

			void main() {

				vec3 outputDirection = normalize( vOutputDirection );
				vec2 uv = equirectUv( outputDirection );

				gl_FragColor = vec4( texture2D ( envMap, uv ).rgb, 1.0 );

			}
		`,blending:jn,depthTest:!1,depthWrite:!1})}function Pc(){return new An({name:"CubemapToCubeUV",uniforms:{envMap:{value:null},flipEnvMap:{value:-1}},vertexShader:il(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			uniform float flipEnvMap;

			varying vec3 vOutputDirection;

			uniform samplerCube envMap;

			void main() {

				gl_FragColor = textureCube( envMap, vec3( flipEnvMap * vOutputDirection.x, vOutputDirection.yz ) );

			}
		`,blending:jn,depthTest:!1,depthWrite:!1})}function il(){return`

		precision mediump float;
		precision mediump int;

		attribute float faceIndex;

		varying vec3 vOutputDirection;

		// RH coordinate system; PMREM face-indexing convention
		vec3 getDirection( vec2 uv, float face ) {

			uv = 2.0 * uv - 1.0;

			vec3 direction = vec3( uv, 1.0 );

			if ( face == 0.0 ) {

				direction = direction.zyx; // ( 1, v, u ) pos x

			} else if ( face == 1.0 ) {

				direction = direction.xzy;
				direction.xz *= -1.0; // ( -u, 1, -v ) pos y

			} else if ( face == 2.0 ) {

				direction.x *= -1.0; // ( -u, v, 1 ) pos z

			} else if ( face == 3.0 ) {

				direction = direction.zyx;
				direction.xz *= -1.0; // ( -1, v, -u ) neg x

			} else if ( face == 4.0 ) {

				direction = direction.xzy;
				direction.xy *= -1.0; // ( -u, -1, v ) neg y

			} else if ( face == 5.0 ) {

				direction.z *= -1.0; // ( u, v, -1 ) neg z

			}

			return direction;

		}

		void main() {

			vOutputDirection = getDirection( uv, faceIndex );
			gl_Position = vec4( position, 1.0 );

		}
	`}function Um(n){let t=new WeakMap,e=null;function i(l){if(l&&l.isTexture){let u=l.mapping,f=u===ha||u===ua,p=u===os||u===as;if(f||p)if(l.isRenderTargetTexture&&l.needsPMREMUpdate===!0){l.needsPMREMUpdate=!1;let m=t.get(l);return e===null&&(e=new $r(n)),m=f?e.fromEquirectangular(l,m):e.fromCubemap(l,m),t.set(l,m),m.texture}else{if(t.has(l))return t.get(l).texture;{let m=l.image;if(f&&m&&m.height>0||p&&m&&r(m)){e===null&&(e=new $r(n));let _=f?e.fromEquirectangular(l):e.fromCubemap(l);return t.set(l,_),l.addEventListener("dispose",o),_.texture}else return null}}}return l}function r(l){let u=0,f=6;for(let p=0;p<f;p++)l[p]!==void 0&&u++;return u===f}function o(l){let u=l.target;u.removeEventListener("dispose",o);let f=t.get(u);f!==void 0&&(t.delete(u),f.dispose())}function c(){t=new WeakMap,e!==null&&(e.dispose(),e=null)}return{get:i,dispose:c}}function Fm(n){let t={};function e(i){if(t[i]!==void 0)return t[i];let r;switch(i){case"WEBGL_depth_texture":r=n.getExtension("WEBGL_depth_texture")||n.getExtension("MOZ_WEBGL_depth_texture")||n.getExtension("WEBKIT_WEBGL_depth_texture");break;case"EXT_texture_filter_anisotropic":r=n.getExtension("EXT_texture_filter_anisotropic")||n.getExtension("MOZ_EXT_texture_filter_anisotropic")||n.getExtension("WEBKIT_EXT_texture_filter_anisotropic");break;case"WEBGL_compressed_texture_s3tc":r=n.getExtension("WEBGL_compressed_texture_s3tc")||n.getExtension("MOZ_WEBGL_compressed_texture_s3tc")||n.getExtension("WEBKIT_WEBGL_compressed_texture_s3tc");break;case"WEBGL_compressed_texture_pvrtc":r=n.getExtension("WEBGL_compressed_texture_pvrtc")||n.getExtension("WEBKIT_WEBGL_compressed_texture_pvrtc");break;default:r=n.getExtension(i)}return t[i]=r,r}return{has:function(i){return e(i)!==null},init:function(i){i.isWebGL2?(e("EXT_color_buffer_float"),e("WEBGL_clip_cull_distance")):(e("WEBGL_depth_texture"),e("OES_texture_float"),e("OES_texture_half_float"),e("OES_texture_half_float_linear"),e("OES_standard_derivatives"),e("OES_element_index_uint"),e("OES_vertex_array_object"),e("ANGLE_instanced_arrays")),e("OES_texture_float_linear"),e("EXT_color_buffer_half_float"),e("WEBGL_multisampled_render_to_texture")},get:function(i){let r=e(i);return r===null&&console.warn("THREE.WebGLRenderer: "+i+" extension not supported."),r}}}function Bm(n,t,e,i){let r={},o=new WeakMap;function c(m){let _=m.target;_.index!==null&&t.remove(_.index);for(let M in _.attributes)t.remove(_.attributes[M]);for(let M in _.morphAttributes){let T=_.morphAttributes[M];for(let y=0,x=T.length;y<x;y++)t.remove(T[y])}_.removeEventListener("dispose",c),delete r[_.id];let v=o.get(_);v&&(t.remove(v),o.delete(_)),i.releaseStatesOfGeometry(_),_.isInstancedBufferGeometry===!0&&delete _._maxInstanceCount,e.memory.geometries--}function l(m,_){return r[_.id]===!0||(_.addEventListener("dispose",c),r[_.id]=!0,e.memory.geometries++),_}function u(m){let _=m.attributes;for(let M in _)t.update(_[M],n.ARRAY_BUFFER);let v=m.morphAttributes;for(let M in v){let T=v[M];for(let y=0,x=T.length;y<x;y++)t.update(T[y],n.ARRAY_BUFFER)}}function f(m){let _=[],v=m.index,M=m.attributes.position,T=0;if(v!==null){let L=v.array;T=v.version;for(let S=0,I=L.length;S<I;S+=3){let H=L[S+0],F=L[S+1],B=L[S+2];_.push(H,F,F,B,B,H)}}else if(M!==void 0){let L=M.array;T=M.version;for(let S=0,I=L.length/3-1;S<I;S+=3){let H=S+0,F=S+1,B=S+2;_.push(H,F,F,B,B,H)}}else return;let y=new(_h(_)?Yr:Wr)(_,1);y.version=T;let x=o.get(m);x&&t.remove(x),o.set(m,y)}function p(m){let _=o.get(m);if(_){let v=m.index;v!==null&&_.version<v.version&&f(m)}else f(m);return o.get(m)}return{get:l,update:u,getWireframeAttribute:p}}function zm(n,t,e,i){let r=i.isWebGL2,o;function c(v){o=v}let l,u;function f(v){l=v.type,u=v.bytesPerElement}function p(v,M){n.drawElements(o,M,l,v*u),e.update(M,o,1)}function m(v,M,T){if(T===0)return;let y,x;if(r)y=n,x="drawElementsInstanced";else if(y=t.get("ANGLE_instanced_arrays"),x="drawElementsInstancedANGLE",y===null){console.error("THREE.WebGLIndexedBufferRenderer: using THREE.InstancedBufferGeometry but hardware does not support extension ANGLE_instanced_arrays.");return}y[x](o,M,l,v*u,T),e.update(M,o,T)}function _(v,M,T){if(T===0)return;let y=t.get("WEBGL_multi_draw");if(y===null)for(let x=0;x<T;x++)this.render(v[x]/u,M[x]);else{y.multiDrawElementsWEBGL(o,M,0,l,v,0,T);let x=0;for(let L=0;L<T;L++)x+=M[L];e.update(x,o,1)}}this.setMode=c,this.setIndex=f,this.render=p,this.renderInstances=m,this.renderMultiDraw=_}function km(n){let t={geometries:0,textures:0},e={frame:0,calls:0,triangles:0,points:0,lines:0};function i(o,c,l){switch(e.calls++,c){case n.TRIANGLES:e.triangles+=l*(o/3);break;case n.LINES:e.lines+=l*(o/2);break;case n.LINE_STRIP:e.lines+=l*(o-1);break;case n.LINE_LOOP:e.lines+=l*o;break;case n.POINTS:e.points+=l*o;break;default:console.error("THREE.WebGLInfo: Unknown draw mode:",c);break}}function r(){e.calls=0,e.triangles=0,e.points=0,e.lines=0}return{memory:t,render:e,programs:null,autoReset:!0,reset:r,update:i}}function Vm(n,t){return n[0]-t[0]}function Hm(n,t){return Math.abs(t[1])-Math.abs(n[1])}function Gm(n,t,e){let i={},r=new Float32Array(8),o=new WeakMap,c=new ke,l=[];for(let f=0;f<8;f++)l[f]=[f,0];function u(f,p,m){let _=f.morphTargetInfluences;if(t.isWebGL2===!0){let v=p.morphAttributes.position||p.morphAttributes.normal||p.morphAttributes.color,M=v!==void 0?v.length:0,T=o.get(p);if(T===void 0||T.count!==M){let U=function(){J.dispose(),o.delete(p),p.removeEventListener("dispose",U)};T!==void 0&&T.texture.dispose();let L=p.morphAttributes.position!==void 0,S=p.morphAttributes.normal!==void 0,I=p.morphAttributes.color!==void 0,H=p.morphAttributes.position||[],F=p.morphAttributes.normal||[],B=p.morphAttributes.color||[],et=0;L===!0&&(et=1),S===!0&&(et=2),I===!0&&(et=3);let ft=p.attributes.position.count*et,E=1;ft>t.maxTextureSize&&(E=Math.ceil(ft/t.maxTextureSize),ft=t.maxTextureSize);let w=new Float32Array(ft*E*4*M),J=new Xr(w,ft,E,M);J.type=kn,J.needsUpdate=!0;let j=et*4;for(let O=0;O<M;O++){let q=H[O],N=F[O],P=B[O],W=ft*E*4*O;for(let Z=0;Z<q.count;Z++){let K=Z*j;L===!0&&(c.fromBufferAttribute(q,Z),w[W+K+0]=c.x,w[W+K+1]=c.y,w[W+K+2]=c.z,w[W+K+3]=0),S===!0&&(c.fromBufferAttribute(N,Z),w[W+K+4]=c.x,w[W+K+5]=c.y,w[W+K+6]=c.z,w[W+K+7]=0),I===!0&&(c.fromBufferAttribute(P,Z),w[W+K+8]=c.x,w[W+K+9]=c.y,w[W+K+10]=c.z,w[W+K+11]=P.itemSize===4?c.w:1)}}T={count:M,texture:J,size:new bt(ft,E)},o.set(p,T),p.addEventListener("dispose",U)}let y=0;for(let L=0;L<_.length;L++)y+=_[L];let x=p.morphTargetsRelative?1:1-y;m.getUniforms().setValue(n,"morphTargetBaseInfluence",x),m.getUniforms().setValue(n,"morphTargetInfluences",_),m.getUniforms().setValue(n,"morphTargetsTexture",T.texture,e),m.getUniforms().setValue(n,"morphTargetsTextureSize",T.size)}else{let v=_===void 0?0:_.length,M=i[p.id];if(M===void 0||M.length!==v){M=[];for(let S=0;S<v;S++)M[S]=[S,0];i[p.id]=M}for(let S=0;S<v;S++){let I=M[S];I[0]=S,I[1]=_[S]}M.sort(Hm);for(let S=0;S<8;S++)S<v&&M[S][1]?(l[S][0]=M[S][0],l[S][1]=M[S][1]):(l[S][0]=Number.MAX_SAFE_INTEGER,l[S][1]=0);l.sort(Vm);let T=p.morphAttributes.position,y=p.morphAttributes.normal,x=0;for(let S=0;S<8;S++){let I=l[S],H=I[0],F=I[1];H!==Number.MAX_SAFE_INTEGER&&F?(T&&p.getAttribute("morphTarget"+S)!==T[H]&&p.setAttribute("morphTarget"+S,T[H]),y&&p.getAttribute("morphNormal"+S)!==y[H]&&p.setAttribute("morphNormal"+S,y[H]),r[S]=F,x+=F):(T&&p.hasAttribute("morphTarget"+S)===!0&&p.deleteAttribute("morphTarget"+S),y&&p.hasAttribute("morphNormal"+S)===!0&&p.deleteAttribute("morphNormal"+S),r[S]=0)}let L=p.morphTargetsRelative?1:1-x;m.getUniforms().setValue(n,"morphTargetBaseInfluence",L),m.getUniforms().setValue(n,"morphTargetInfluences",r)}}return{update:u}}function Xm(n,t,e,i){let r=new WeakMap;function o(u){let f=i.render.frame,p=u.geometry,m=t.get(u,p);if(r.get(m)!==f&&(t.update(m),r.set(m,f)),u.isInstancedMesh&&(u.hasEventListener("dispose",l)===!1&&u.addEventListener("dispose",l),r.get(u)!==f&&(e.update(u.instanceMatrix,n.ARRAY_BUFFER),u.instanceColor!==null&&e.update(u.instanceColor,n.ARRAY_BUFFER),r.set(u,f))),u.isSkinnedMesh){let _=u.skeleton;r.get(_)!==f&&(_.update(),r.set(_,f))}return m}function c(){r=new WeakMap}function l(u){let f=u.target;f.removeEventListener("dispose",l),e.remove(f.instanceMatrix),f.instanceColor!==null&&e.remove(f.instanceColor)}return{update:o,dispose:c}}var jr=class extends fn{constructor(t,e,i,r,o,c,l,u,f,p){if(p=p!==void 0?p:yi,p!==yi&&p!==ls)throw new Error("DepthTexture format must be either THREE.DepthFormat or THREE.DepthStencilFormat");i===void 0&&p===yi&&(i=$n),i===void 0&&p===ls&&(i=_i),super(null,r,o,c,l,u,p,i,f),this.isDepthTexture=!0,this.image={width:t,height:e},this.magFilter=l!==void 0?l:Ke,this.minFilter=u!==void 0?u:Ke,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(t){return super.copy(t),this.compareFunction=t.compareFunction,this}toJSON(t){let e=super.toJSON(t);return this.compareFunction!==null&&(e.compareFunction=this.compareFunction),e}},Mh=new fn,Sh=new jr(1,1);Sh.compareFunction=gh;var bh=new Xr,Th=new _a,Eh=new Zr,Cc=[],Ic=[],Rc=new Float32Array(16),Lc=new Float32Array(9),Dc=new Float32Array(4);function ms(n,t,e){let i=n[0];if(i<=0||i>0)return n;let r=t*e,o=Cc[r];if(o===void 0&&(o=new Float32Array(r),Cc[r]=o),t!==0){i.toArray(o,0);for(let c=1,l=0;c!==t;++c)l+=e,n[c].toArray(o,l)}return o}function Oe(n,t){if(n.length!==t.length)return!1;for(let e=0,i=n.length;e<i;e++)if(n[e]!==t[e])return!1;return!0}function Ue(n,t){for(let e=0,i=t.length;e<i;e++)n[e]=t[e]}function po(n,t){let e=Ic[t];e===void 0&&(e=new Int32Array(t),Ic[t]=e);for(let i=0;i!==t;++i)e[i]=n.allocateTextureUnit();return e}function Wm(n,t){let e=this.cache;e[0]!==t&&(n.uniform1f(this.addr,t),e[0]=t)}function Ym(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(n.uniform2f(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(Oe(e,t))return;n.uniform2fv(this.addr,t),Ue(e,t)}}function qm(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(n.uniform3f(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else if(t.r!==void 0)(e[0]!==t.r||e[1]!==t.g||e[2]!==t.b)&&(n.uniform3f(this.addr,t.r,t.g,t.b),e[0]=t.r,e[1]=t.g,e[2]=t.b);else{if(Oe(e,t))return;n.uniform3fv(this.addr,t),Ue(e,t)}}function Zm(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(n.uniform4f(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(Oe(e,t))return;n.uniform4fv(this.addr,t),Ue(e,t)}}function Jm(n,t){let e=this.cache,i=t.elements;if(i===void 0){if(Oe(e,t))return;n.uniformMatrix2fv(this.addr,!1,t),Ue(e,t)}else{if(Oe(e,i))return;Dc.set(i),n.uniformMatrix2fv(this.addr,!1,Dc),Ue(e,i)}}function Km(n,t){let e=this.cache,i=t.elements;if(i===void 0){if(Oe(e,t))return;n.uniformMatrix3fv(this.addr,!1,t),Ue(e,t)}else{if(Oe(e,i))return;Lc.set(i),n.uniformMatrix3fv(this.addr,!1,Lc),Ue(e,i)}}function $m(n,t){let e=this.cache,i=t.elements;if(i===void 0){if(Oe(e,t))return;n.uniformMatrix4fv(this.addr,!1,t),Ue(e,t)}else{if(Oe(e,i))return;Rc.set(i),n.uniformMatrix4fv(this.addr,!1,Rc),Ue(e,i)}}function jm(n,t){let e=this.cache;e[0]!==t&&(n.uniform1i(this.addr,t),e[0]=t)}function Qm(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(n.uniform2i(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(Oe(e,t))return;n.uniform2iv(this.addr,t),Ue(e,t)}}function tg(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(n.uniform3i(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(Oe(e,t))return;n.uniform3iv(this.addr,t),Ue(e,t)}}function eg(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(n.uniform4i(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(Oe(e,t))return;n.uniform4iv(this.addr,t),Ue(e,t)}}function ng(n,t){let e=this.cache;e[0]!==t&&(n.uniform1ui(this.addr,t),e[0]=t)}function ig(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(n.uniform2ui(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(Oe(e,t))return;n.uniform2uiv(this.addr,t),Ue(e,t)}}function sg(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(n.uniform3ui(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(Oe(e,t))return;n.uniform3uiv(this.addr,t),Ue(e,t)}}function rg(n,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(n.uniform4ui(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(Oe(e,t))return;n.uniform4uiv(this.addr,t),Ue(e,t)}}function og(n,t,e){let i=this.cache,r=e.allocateTextureUnit();i[0]!==r&&(n.uniform1i(this.addr,r),i[0]=r);let o=this.type===n.SAMPLER_2D_SHADOW?Sh:Mh;e.setTexture2D(t||o,r)}function ag(n,t,e){let i=this.cache,r=e.allocateTextureUnit();i[0]!==r&&(n.uniform1i(this.addr,r),i[0]=r),e.setTexture3D(t||Th,r)}function lg(n,t,e){let i=this.cache,r=e.allocateTextureUnit();i[0]!==r&&(n.uniform1i(this.addr,r),i[0]=r),e.setTextureCube(t||Eh,r)}function cg(n,t,e){let i=this.cache,r=e.allocateTextureUnit();i[0]!==r&&(n.uniform1i(this.addr,r),i[0]=r),e.setTexture2DArray(t||bh,r)}function hg(n){switch(n){case 5126:return Wm;case 35664:return Ym;case 35665:return qm;case 35666:return Zm;case 35674:return Jm;case 35675:return Km;case 35676:return $m;case 5124:case 35670:return jm;case 35667:case 35671:return Qm;case 35668:case 35672:return tg;case 35669:case 35673:return eg;case 5125:return ng;case 36294:return ig;case 36295:return sg;case 36296:return rg;case 35678:case 36198:case 36298:case 36306:case 35682:return og;case 35679:case 36299:case 36307:return ag;case 35680:case 36300:case 36308:case 36293:return lg;case 36289:case 36303:case 36311:case 36292:return cg}}function ug(n,t){n.uniform1fv(this.addr,t)}function fg(n,t){let e=ms(t,this.size,2);n.uniform2fv(this.addr,e)}function dg(n,t){let e=ms(t,this.size,3);n.uniform3fv(this.addr,e)}function pg(n,t){let e=ms(t,this.size,4);n.uniform4fv(this.addr,e)}function mg(n,t){let e=ms(t,this.size,4);n.uniformMatrix2fv(this.addr,!1,e)}function gg(n,t){let e=ms(t,this.size,9);n.uniformMatrix3fv(this.addr,!1,e)}function _g(n,t){let e=ms(t,this.size,16);n.uniformMatrix4fv(this.addr,!1,e)}function yg(n,t){n.uniform1iv(this.addr,t)}function xg(n,t){n.uniform2iv(this.addr,t)}function vg(n,t){n.uniform3iv(this.addr,t)}function Mg(n,t){n.uniform4iv(this.addr,t)}function Sg(n,t){n.uniform1uiv(this.addr,t)}function bg(n,t){n.uniform2uiv(this.addr,t)}function Tg(n,t){n.uniform3uiv(this.addr,t)}function Eg(n,t){n.uniform4uiv(this.addr,t)}function wg(n,t,e){let i=this.cache,r=t.length,o=po(e,r);Oe(i,o)||(n.uniform1iv(this.addr,o),Ue(i,o));for(let c=0;c!==r;++c)e.setTexture2D(t[c]||Mh,o[c])}function Ag(n,t,e){let i=this.cache,r=t.length,o=po(e,r);Oe(i,o)||(n.uniform1iv(this.addr,o),Ue(i,o));for(let c=0;c!==r;++c)e.setTexture3D(t[c]||Th,o[c])}function Pg(n,t,e){let i=this.cache,r=t.length,o=po(e,r);Oe(i,o)||(n.uniform1iv(this.addr,o),Ue(i,o));for(let c=0;c!==r;++c)e.setTextureCube(t[c]||Eh,o[c])}function Cg(n,t,e){let i=this.cache,r=t.length,o=po(e,r);Oe(i,o)||(n.uniform1iv(this.addr,o),Ue(i,o));for(let c=0;c!==r;++c)e.setTexture2DArray(t[c]||bh,o[c])}function Ig(n){switch(n){case 5126:return ug;case 35664:return fg;case 35665:return dg;case 35666:return pg;case 35674:return mg;case 35675:return gg;case 35676:return _g;case 5124:case 35670:return yg;case 35667:case 35671:return xg;case 35668:case 35672:return vg;case 35669:case 35673:return Mg;case 5125:return Sg;case 36294:return bg;case 36295:return Tg;case 36296:return Eg;case 35678:case 36198:case 36298:case 36306:case 35682:return wg;case 35679:case 36299:case 36307:return Ag;case 35680:case 36300:case 36308:case 36293:return Pg;case 36289:case 36303:case 36311:case 36292:return Cg}}var va=class{constructor(t,e,i){this.id=t,this.addr=i,this.cache=[],this.type=e.type,this.setValue=hg(e.type)}},Ma=class{constructor(t,e,i){this.id=t,this.addr=i,this.cache=[],this.type=e.type,this.size=e.size,this.setValue=Ig(e.type)}},Sa=class{constructor(t){this.id=t,this.seq=[],this.map={}}setValue(t,e,i){let r=this.seq;for(let o=0,c=r.length;o!==c;++o){let l=r[o];l.setValue(t,e[l.id],i)}}},ea=/(\w+)(\])?(\[|\.)?/g;function Nc(n,t){n.seq.push(t),n.map[t.id]=t}function Rg(n,t,e){let i=n.name,r=i.length;for(ea.lastIndex=0;;){let o=ea.exec(i),c=ea.lastIndex,l=o[1],u=o[2]==="]",f=o[3];if(u&&(l=l|0),f===void 0||f==="["&&c+2===r){Nc(e,f===void 0?new va(l,n,t):new Ma(l,n,t));break}else{let m=e.map[l];m===void 0&&(m=new Sa(l),Nc(e,m)),e=m}}}var rs=class{constructor(t,e){this.seq=[],this.map={};let i=t.getProgramParameter(e,t.ACTIVE_UNIFORMS);for(let r=0;r<i;++r){let o=t.getActiveUniform(e,r),c=t.getUniformLocation(e,o.name);Rg(o,c,this)}}setValue(t,e,i,r){let o=this.map[e];o!==void 0&&o.setValue(t,i,r)}setOptional(t,e,i){let r=e[i];r!==void 0&&this.setValue(t,i,r)}static upload(t,e,i,r){for(let o=0,c=e.length;o!==c;++o){let l=e[o],u=i[l.id];u.needsUpdate!==!1&&l.setValue(t,u.value,r)}}static seqWithValue(t,e){let i=[];for(let r=0,o=t.length;r!==o;++r){let c=t[r];c.id in e&&i.push(c)}return i}};function Oc(n,t,e){let i=n.createShader(t);return n.shaderSource(i,e),n.compileShader(i),i}var Lg=37297,Dg=0;function Ng(n,t){let e=n.split(`
`),i=[],r=Math.max(t-6,0),o=Math.min(t+6,e.length);for(let c=r;c<o;c++){let l=c+1;i.push(`${l===t?">":" "} ${l}: ${e[c]}`)}return i.join(`
`)}function Og(n){let t=me.getPrimaries(me.workingColorSpace),e=me.getPrimaries(n),i;switch(t===e?i="":t===Br&&e===Fr?i="LinearDisplayP3ToLinearSRGB":t===Fr&&e===Br&&(i="LinearSRGBToLinearDisplayP3"),n){case Hn:case fo:return[i,"LinearTransferOETF"];case De:case el:return[i,"sRGBTransferOETF"];default:return console.warn("THREE.WebGLProgram: Unsupported color space:",n),[i,"LinearTransferOETF"]}}function Uc(n,t,e){let i=n.getShaderParameter(t,n.COMPILE_STATUS),r=n.getShaderInfoLog(t).trim();if(i&&r==="")return"";let o=/ERROR: 0:(\d+)/.exec(r);if(o){let c=parseInt(o[1]);return e.toUpperCase()+`

`+r+`

`+Ng(n.getShaderSource(t),c)}else return r}function Ug(n,t){let e=Og(t);return`vec4 ${n}( vec4 value ) { return ${e[0]}( ${e[1]}( value ) ); }`}function Fg(n,t){let e;switch(t){case Hu:e="Linear";break;case Gu:e="Reinhard";break;case Xu:e="OptimizedCineon";break;case Wu:e="ACESFilmic";break;case qu:e="AgX";break;case Yu:e="Custom";break;default:console.warn("THREE.WebGLProgram: Unsupported toneMapping:",t),e="Linear"}return"vec3 "+n+"( vec3 color ) { return "+e+"ToneMapping( color ); }"}function Bg(n){return[n.extensionDerivatives||n.envMapCubeUVHeight||n.bumpMap||n.normalMapTangentSpace||n.clearcoatNormalMap||n.flatShading||n.alphaToCoverage||n.shaderID==="physical"?"#extension GL_OES_standard_derivatives : enable":"",(n.extensionFragDepth||n.logarithmicDepthBuffer)&&n.rendererExtensionFragDepth?"#extension GL_EXT_frag_depth : enable":"",n.extensionDrawBuffers&&n.rendererExtensionDrawBuffers?"#extension GL_EXT_draw_buffers : require":"",(n.extensionShaderTextureLOD||n.envMap||n.transmission)&&n.rendererExtensionShaderTextureLod?"#extension GL_EXT_shader_texture_lod : enable":""].filter(Qi).join(`
`)}function zg(n){return[n.extensionClipCullDistance?"#extension GL_ANGLE_clip_cull_distance : require":"",n.extensionMultiDraw?"#extension GL_ANGLE_multi_draw : require":""].filter(Qi).join(`
`)}function kg(n){let t=[];for(let e in n){let i=n[e];i!==!1&&t.push("#define "+e+" "+i)}return t.join(`
`)}function Vg(n,t){let e={},i=n.getProgramParameter(t,n.ACTIVE_ATTRIBUTES);for(let r=0;r<i;r++){let o=n.getActiveAttrib(t,r),c=o.name,l=1;o.type===n.FLOAT_MAT2&&(l=2),o.type===n.FLOAT_MAT3&&(l=3),o.type===n.FLOAT_MAT4&&(l=4),e[c]={type:o.type,location:n.getAttribLocation(t,c),locationSize:l}}return e}function Qi(n){return n!==""}function Fc(n,t){let e=t.numSpotLightShadows+t.numSpotLightMaps-t.numSpotLightShadowsWithMaps;return n.replace(/NUM_DIR_LIGHTS/g,t.numDirLights).replace(/NUM_SPOT_LIGHTS/g,t.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,t.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,e).replace(/NUM_RECT_AREA_LIGHTS/g,t.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,t.numPointLights).replace(/NUM_HEMI_LIGHTS/g,t.numHemiLights).replace(/NUM_DIR_LIGHT_SHADOWS/g,t.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,t.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,t.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,t.numPointLightShadows)}function Bc(n,t){return n.replace(/NUM_CLIPPING_PLANES/g,t.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,t.numClippingPlanes-t.numClipIntersection)}var Hg=/^[ \t]*#include +<([\w\d./]+)>/gm;function ba(n){return n.replace(Hg,Xg)}var Gg=new Map([["encodings_fragment","colorspace_fragment"],["encodings_pars_fragment","colorspace_pars_fragment"],["output_fragment","opaque_fragment"]]);function Xg(n,t){let e=oe[t];if(e===void 0){let i=Gg.get(t);if(i!==void 0)e=oe[i],console.warn('THREE.WebGLRenderer: Shader chunk "%s" has been deprecated. Use "%s" instead.',t,i);else throw new Error("Can not resolve #include <"+t+">")}return ba(e)}var Wg=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function zc(n){return n.replace(Wg,Yg)}function Yg(n,t,e,i){let r="";for(let o=parseInt(t);o<parseInt(e);o++)r+=i.replace(/\[\s*i\s*\]/g,"[ "+o+" ]").replace(/UNROLLED_LOOP_INDEX/g,o);return r}function kc(n){let t=`precision ${n.precision} float;
	precision ${n.precision} int;
	precision ${n.precision} sampler2D;
	precision ${n.precision} samplerCube;
	`;return n.isWebGL2&&(t+=`precision ${n.precision} sampler3D;
		precision ${n.precision} sampler2DArray;
		precision ${n.precision} sampler2DShadow;
		precision ${n.precision} samplerCubeShadow;
		precision ${n.precision} sampler2DArrayShadow;
		precision ${n.precision} isampler2D;
		precision ${n.precision} isampler3D;
		precision ${n.precision} isamplerCube;
		precision ${n.precision} isampler2DArray;
		precision ${n.precision} usampler2D;
		precision ${n.precision} usampler3D;
		precision ${n.precision} usamplerCube;
		precision ${n.precision} usampler2DArray;
		`),n.precision==="highp"?t+=`
#define HIGH_PRECISION`:n.precision==="mediump"?t+=`
#define MEDIUM_PRECISION`:n.precision==="lowp"&&(t+=`
#define LOW_PRECISION`),t}function qg(n){let t="SHADOWMAP_TYPE_BASIC";return n.shadowMapType===nh?t="SHADOWMAP_TYPE_PCF":n.shadowMapType===gu?t="SHADOWMAP_TYPE_PCF_SOFT":n.shadowMapType===Bn&&(t="SHADOWMAP_TYPE_VSM"),t}function Zg(n){let t="ENVMAP_TYPE_CUBE";if(n.envMap)switch(n.envMapMode){case os:case as:t="ENVMAP_TYPE_CUBE";break;case uo:t="ENVMAP_TYPE_CUBE_UV";break}return t}function Jg(n){let t="ENVMAP_MODE_REFLECTION";if(n.envMap)switch(n.envMapMode){case as:t="ENVMAP_MODE_REFRACTION";break}return t}function Kg(n){let t="ENVMAP_BLENDING_NONE";if(n.envMap)switch(n.combine){case ih:t="ENVMAP_BLENDING_MULTIPLY";break;case ku:t="ENVMAP_BLENDING_MIX";break;case Vu:t="ENVMAP_BLENDING_ADD";break}return t}function $g(n){let t=n.envMapCubeUVHeight;if(t===null)return null;let e=Math.log2(t)-2,i=1/t;return{texelWidth:1/(3*Math.max(Math.pow(2,e),112)),texelHeight:i,maxMip:e}}function jg(n,t,e,i){let r=n.getContext(),o=e.defines,c=e.vertexShader,l=e.fragmentShader,u=qg(e),f=Zg(e),p=Jg(e),m=Kg(e),_=$g(e),v=e.isWebGL2?"":Bg(e),M=zg(e),T=kg(o),y=r.createProgram(),x,L,S=e.glslVersion?"#version "+e.glslVersion+`
`:"";e.isRawShaderMaterial?(x=["#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,T].filter(Qi).join(`
`),x.length>0&&(x+=`
`),L=[v,"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,T].filter(Qi).join(`
`),L.length>0&&(L+=`
`)):(x=[kc(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,T,e.extensionClipCullDistance?"#define USE_CLIP_DISTANCE":"",e.batching?"#define USE_BATCHING":"",e.instancing?"#define USE_INSTANCING":"",e.instancingColor?"#define USE_INSTANCING_COLOR":"",e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.map?"#define USE_MAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+p:"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.displacementMap?"#define USE_DISPLACEMENTMAP":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.mapUv?"#define MAP_UV "+e.mapUv:"",e.alphaMapUv?"#define ALPHAMAP_UV "+e.alphaMapUv:"",e.lightMapUv?"#define LIGHTMAP_UV "+e.lightMapUv:"",e.aoMapUv?"#define AOMAP_UV "+e.aoMapUv:"",e.emissiveMapUv?"#define EMISSIVEMAP_UV "+e.emissiveMapUv:"",e.bumpMapUv?"#define BUMPMAP_UV "+e.bumpMapUv:"",e.normalMapUv?"#define NORMALMAP_UV "+e.normalMapUv:"",e.displacementMapUv?"#define DISPLACEMENTMAP_UV "+e.displacementMapUv:"",e.metalnessMapUv?"#define METALNESSMAP_UV "+e.metalnessMapUv:"",e.roughnessMapUv?"#define ROUGHNESSMAP_UV "+e.roughnessMapUv:"",e.anisotropyMapUv?"#define ANISOTROPYMAP_UV "+e.anisotropyMapUv:"",e.clearcoatMapUv?"#define CLEARCOATMAP_UV "+e.clearcoatMapUv:"",e.clearcoatNormalMapUv?"#define CLEARCOAT_NORMALMAP_UV "+e.clearcoatNormalMapUv:"",e.clearcoatRoughnessMapUv?"#define CLEARCOAT_ROUGHNESSMAP_UV "+e.clearcoatRoughnessMapUv:"",e.iridescenceMapUv?"#define IRIDESCENCEMAP_UV "+e.iridescenceMapUv:"",e.iridescenceThicknessMapUv?"#define IRIDESCENCE_THICKNESSMAP_UV "+e.iridescenceThicknessMapUv:"",e.sheenColorMapUv?"#define SHEEN_COLORMAP_UV "+e.sheenColorMapUv:"",e.sheenRoughnessMapUv?"#define SHEEN_ROUGHNESSMAP_UV "+e.sheenRoughnessMapUv:"",e.specularMapUv?"#define SPECULARMAP_UV "+e.specularMapUv:"",e.specularColorMapUv?"#define SPECULAR_COLORMAP_UV "+e.specularColorMapUv:"",e.specularIntensityMapUv?"#define SPECULAR_INTENSITYMAP_UV "+e.specularIntensityMapUv:"",e.transmissionMapUv?"#define TRANSMISSIONMAP_UV "+e.transmissionMapUv:"",e.thicknessMapUv?"#define THICKNESSMAP_UV "+e.thicknessMapUv:"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexColors?"#define USE_COLOR":"",e.vertexAlphas?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.flatShading?"#define FLAT_SHADED":"",e.skinning?"#define USE_SKINNING":"",e.morphTargets?"#define USE_MORPHTARGETS":"",e.morphNormals&&e.flatShading===!1?"#define USE_MORPHNORMALS":"",e.morphColors&&e.isWebGL2?"#define USE_MORPHCOLORS":"",e.morphTargetsCount>0&&e.isWebGL2?"#define MORPHTARGETS_TEXTURE":"",e.morphTargetsCount>0&&e.isWebGL2?"#define MORPHTARGETS_TEXTURE_STRIDE "+e.morphTextureStride:"",e.morphTargetsCount>0&&e.isWebGL2?"#define MORPHTARGETS_COUNT "+e.morphTargetsCount:"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+u:"",e.sizeAttenuation?"#define USE_SIZEATTENUATION":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.useLegacyLights?"#define LEGACY_LIGHTS":"",e.logarithmicDepthBuffer?"#define USE_LOGDEPTHBUF":"",e.logarithmicDepthBuffer&&e.rendererExtensionFragDepth?"#define USE_LOGDEPTHBUF_EXT":"","uniform mat4 modelMatrix;","uniform mat4 modelViewMatrix;","uniform mat4 projectionMatrix;","uniform mat4 viewMatrix;","uniform mat3 normalMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;","#ifdef USE_INSTANCING","	attribute mat4 instanceMatrix;","#endif","#ifdef USE_INSTANCING_COLOR","	attribute vec3 instanceColor;","#endif","attribute vec3 position;","attribute vec3 normal;","attribute vec2 uv;","#ifdef USE_UV1","	attribute vec2 uv1;","#endif","#ifdef USE_UV2","	attribute vec2 uv2;","#endif","#ifdef USE_UV3","	attribute vec2 uv3;","#endif","#ifdef USE_TANGENT","	attribute vec4 tangent;","#endif","#if defined( USE_COLOR_ALPHA )","	attribute vec4 color;","#elif defined( USE_COLOR )","	attribute vec3 color;","#endif","#if ( defined( USE_MORPHTARGETS ) && ! defined( MORPHTARGETS_TEXTURE ) )","	attribute vec3 morphTarget0;","	attribute vec3 morphTarget1;","	attribute vec3 morphTarget2;","	attribute vec3 morphTarget3;","	#ifdef USE_MORPHNORMALS","		attribute vec3 morphNormal0;","		attribute vec3 morphNormal1;","		attribute vec3 morphNormal2;","		attribute vec3 morphNormal3;","	#else","		attribute vec3 morphTarget4;","		attribute vec3 morphTarget5;","		attribute vec3 morphTarget6;","		attribute vec3 morphTarget7;","	#endif","#endif","#ifdef USE_SKINNING","	attribute vec4 skinIndex;","	attribute vec4 skinWeight;","#endif",`
`].filter(Qi).join(`
`),L=[v,kc(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,T,e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.alphaToCoverage?"#define ALPHA_TO_COVERAGE":"",e.map?"#define USE_MAP":"",e.matcap?"#define USE_MATCAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+f:"",e.envMap?"#define "+p:"",e.envMap?"#define "+m:"",_?"#define CUBEUV_TEXEL_WIDTH "+_.texelWidth:"",_?"#define CUBEUV_TEXEL_HEIGHT "+_.texelHeight:"",_?"#define CUBEUV_MAX_MIP "+_.maxMip+".0":"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoat?"#define USE_CLEARCOAT":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.iridescence?"#define USE_IRIDESCENCE":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaTest?"#define USE_ALPHATEST":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.sheen?"#define USE_SHEEN":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexColors||e.instancingColor?"#define USE_COLOR":"",e.vertexAlphas?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.gradientMap?"#define USE_GRADIENTMAP":"",e.flatShading?"#define FLAT_SHADED":"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+u:"",e.premultipliedAlpha?"#define PREMULTIPLIED_ALPHA":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.useLegacyLights?"#define LEGACY_LIGHTS":"",e.decodeVideoTexture?"#define DECODE_VIDEO_TEXTURE":"",e.logarithmicDepthBuffer?"#define USE_LOGDEPTHBUF":"",e.logarithmicDepthBuffer&&e.rendererExtensionFragDepth?"#define USE_LOGDEPTHBUF_EXT":"","uniform mat4 viewMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;",e.toneMapping!==Qn?"#define TONE_MAPPING":"",e.toneMapping!==Qn?oe.tonemapping_pars_fragment:"",e.toneMapping!==Qn?Fg("toneMapping",e.toneMapping):"",e.dithering?"#define DITHERING":"",e.opaque?"#define OPAQUE":"",oe.colorspace_pars_fragment,Ug("linearToOutputTexel",e.outputColorSpace),e.useDepthPacking?"#define DEPTH_PACKING "+e.depthPacking:"",`
`].filter(Qi).join(`
`)),c=ba(c),c=Fc(c,e),c=Bc(c,e),l=ba(l),l=Fc(l,e),l=Bc(l,e),c=zc(c),l=zc(l),e.isWebGL2&&e.isRawShaderMaterial!==!0&&(S=`#version 300 es
`,x=[M,"precision mediump sampler2DArray;","#define attribute in","#define varying out","#define texture2D texture"].join(`
`)+`
`+x,L=["precision mediump sampler2DArray;","#define varying in",e.glslVersion===ic?"":"layout(location = 0) out highp vec4 pc_fragColor;",e.glslVersion===ic?"":"#define gl_FragColor pc_fragColor","#define gl_FragDepthEXT gl_FragDepth","#define texture2D texture","#define textureCube texture","#define texture2DProj textureProj","#define texture2DLodEXT textureLod","#define texture2DProjLodEXT textureProjLod","#define textureCubeLodEXT textureLod","#define texture2DGradEXT textureGrad","#define texture2DProjGradEXT textureProjGrad","#define textureCubeGradEXT textureGrad"].join(`
`)+`
`+L);let I=S+x+c,H=S+L+l,F=Oc(r,r.VERTEX_SHADER,I),B=Oc(r,r.FRAGMENT_SHADER,H);r.attachShader(y,F),r.attachShader(y,B),e.index0AttributeName!==void 0?r.bindAttribLocation(y,0,e.index0AttributeName):e.morphTargets===!0&&r.bindAttribLocation(y,0,"position"),r.linkProgram(y);function et(J){if(n.debug.checkShaderErrors){let j=r.getProgramInfoLog(y).trim(),U=r.getShaderInfoLog(F).trim(),O=r.getShaderInfoLog(B).trim(),q=!0,N=!0;if(r.getProgramParameter(y,r.LINK_STATUS)===!1)if(q=!1,typeof n.debug.onShaderError=="function")n.debug.onShaderError(r,y,F,B);else{let P=Uc(r,F,"vertex"),W=Uc(r,B,"fragment");console.error("THREE.WebGLProgram: Shader Error "+r.getError()+" - VALIDATE_STATUS "+r.getProgramParameter(y,r.VALIDATE_STATUS)+`

Material Name: `+J.name+`
Material Type: `+J.type+`

Program Info Log: `+j+`
`+P+`
`+W)}else j!==""?console.warn("THREE.WebGLProgram: Program Info Log:",j):(U===""||O==="")&&(N=!1);N&&(J.diagnostics={runnable:q,programLog:j,vertexShader:{log:U,prefix:x},fragmentShader:{log:O,prefix:L}})}r.deleteShader(F),r.deleteShader(B),ft=new rs(r,y),E=Vg(r,y)}let ft;this.getUniforms=function(){return ft===void 0&&et(this),ft};let E;this.getAttributes=function(){return E===void 0&&et(this),E};let w=e.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return w===!1&&(w=r.getProgramParameter(y,Lg)),w},this.destroy=function(){i.releaseStatesOfProgram(this),r.deleteProgram(y),this.program=void 0},this.type=e.shaderType,this.name=e.shaderName,this.id=Dg++,this.cacheKey=t,this.usedTimes=1,this.program=y,this.vertexShader=F,this.fragmentShader=B,this}var Qg=0,Ta=class{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(t){let e=t.vertexShader,i=t.fragmentShader,r=this._getShaderStage(e),o=this._getShaderStage(i),c=this._getShaderCacheForMaterial(t);return c.has(r)===!1&&(c.add(r),r.usedTimes++),c.has(o)===!1&&(c.add(o),o.usedTimes++),this}remove(t){let e=this.materialCache.get(t);for(let i of e)i.usedTimes--,i.usedTimes===0&&this.shaderCache.delete(i.code);return this.materialCache.delete(t),this}getVertexShaderID(t){return this._getShaderStage(t.vertexShader).id}getFragmentShaderID(t){return this._getShaderStage(t.fragmentShader).id}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(t){let e=this.materialCache,i=e.get(t);return i===void 0&&(i=new Set,e.set(t,i)),i}_getShaderStage(t){let e=this.shaderCache,i=e.get(t);return i===void 0&&(i=new Ea(t),e.set(t,i)),i}},Ea=class{constructor(t){this.id=Qg++,this.code=t,this.usedTimes=0}};function t0(n,t,e,i,r,o,c){let l=new Fs,u=new Ta,f=new Set,p=[],m=r.isWebGL2,_=r.logarithmicDepthBuffer,v=r.vertexTextures,M=r.precision,T={MeshDepthMaterial:"depth",MeshDistanceMaterial:"distanceRGBA",MeshNormalMaterial:"normal",MeshBasicMaterial:"basic",MeshLambertMaterial:"lambert",MeshPhongMaterial:"phong",MeshToonMaterial:"toon",MeshStandardMaterial:"physical",MeshPhysicalMaterial:"physical",MeshMatcapMaterial:"matcap",LineBasicMaterial:"basic",LineDashedMaterial:"dashed",PointsMaterial:"points",ShadowMaterial:"shadow",SpriteMaterial:"sprite"};function y(E){return f.add(E),E===0?"uv":`uv${E}`}function x(E,w,J,j,U){let O=j.fog,q=U.geometry,N=E.isMeshStandardMaterial?j.environment:null,P=(E.isMeshStandardMaterial?e:t).get(E.envMap||N),W=P&&P.mapping===uo?P.image.height:null,Z=T[E.type];E.precision!==null&&(M=r.getMaxPrecision(E.precision),M!==E.precision&&console.warn("THREE.WebGLProgram.getParameters:",E.precision,"not supported, using",M,"instead."));let K=q.morphAttributes.position||q.morphAttributes.normal||q.morphAttributes.color,$=K!==void 0?K.length:0,Tt=0;q.morphAttributes.position!==void 0&&(Tt=1),q.morphAttributes.normal!==void 0&&(Tt=2),q.morphAttributes.color!==void 0&&(Tt=3);let nt,dt,mt,At;if(Z){let ae=En[Z];nt=ae.vertexShader,dt=ae.fragmentShader}else nt=E.vertexShader,dt=E.fragmentShader,u.update(E),mt=u.getVertexShaderID(E),At=u.getFragmentShaderID(E);let Pt=n.getRenderTarget(),wt=U.isInstancedMesh===!0,kt=U.isBatchedMesh===!0,Ut=!!E.map,k=!!E.matcap,St=!!P,ct=!!E.aoMap,vt=!!E.lightMap,ht=!!E.bumpMap,zt=!!E.normalMap,It=!!E.displacementMap,R=!!E.emissiveMap,A=!!E.metalnessMap,Q=!!E.roughnessMap,st=E.anisotropy>0,at=E.clearcoat>0,ut=E.iridescence>0,Lt=E.sheen>0,_t=E.transmission>0,Ct=st&&!!E.anisotropyMap,Vt=at&&!!E.clearcoatMap,qt=at&&!!E.clearcoatNormalMap,gt=at&&!!E.clearcoatRoughnessMap,te=ut&&!!E.iridescenceMap,ee=ut&&!!E.iridescenceThicknessMap,$t=Lt&&!!E.sheenColorMap,Gt=Lt&&!!E.sheenRoughnessMap,Ft=!!E.specularMap,Dt=!!E.specularColorMap,V=!!E.specularIntensityMap,yt=_t&&!!E.transmissionMap,Nt=_t&&!!E.thicknessMap,Xt=!!E.gradientMap,z=!!E.alphaMap,Et=E.alphaTest>0,Mt=!!E.alphaHash,Ht=!!E.extensions,Yt=Qn;E.toneMapped&&(Pt===null||Pt.isXRRenderTarget===!0)&&(Yt=n.toneMapping);let ue={isWebGL2:m,shaderID:Z,shaderType:E.type,shaderName:E.name,vertexShader:nt,fragmentShader:dt,defines:E.defines,customVertexShaderID:mt,customFragmentShaderID:At,isRawShaderMaterial:E.isRawShaderMaterial===!0,glslVersion:E.glslVersion,precision:M,batching:kt,instancing:wt,instancingColor:wt&&U.instanceColor!==null,supportsVertexTextures:v,outputColorSpace:Pt===null?n.outputColorSpace:Pt.isXRRenderTarget===!0?Pt.texture.colorSpace:Hn,alphaToCoverage:!!E.alphaToCoverage,map:Ut,matcap:k,envMap:St,envMapMode:St&&P.mapping,envMapCubeUVHeight:W,aoMap:ct,lightMap:vt,bumpMap:ht,normalMap:zt,displacementMap:v&&It,emissiveMap:R,normalMapObjectSpace:zt&&E.normalMapType===rf,normalMapTangentSpace:zt&&E.normalMapType===dh,metalnessMap:A,roughnessMap:Q,anisotropy:st,anisotropyMap:Ct,clearcoat:at,clearcoatMap:Vt,clearcoatNormalMap:qt,clearcoatRoughnessMap:gt,iridescence:ut,iridescenceMap:te,iridescenceThicknessMap:ee,sheen:Lt,sheenColorMap:$t,sheenRoughnessMap:Gt,specularMap:Ft,specularColorMap:Dt,specularIntensityMap:V,transmission:_t,transmissionMap:yt,thicknessMap:Nt,gradientMap:Xt,opaque:E.transparent===!1&&E.blending===es&&E.alphaToCoverage===!1,alphaMap:z,alphaTest:Et,alphaHash:Mt,combine:E.combine,mapUv:Ut&&y(E.map.channel),aoMapUv:ct&&y(E.aoMap.channel),lightMapUv:vt&&y(E.lightMap.channel),bumpMapUv:ht&&y(E.bumpMap.channel),normalMapUv:zt&&y(E.normalMap.channel),displacementMapUv:It&&y(E.displacementMap.channel),emissiveMapUv:R&&y(E.emissiveMap.channel),metalnessMapUv:A&&y(E.metalnessMap.channel),roughnessMapUv:Q&&y(E.roughnessMap.channel),anisotropyMapUv:Ct&&y(E.anisotropyMap.channel),clearcoatMapUv:Vt&&y(E.clearcoatMap.channel),clearcoatNormalMapUv:qt&&y(E.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:gt&&y(E.clearcoatRoughnessMap.channel),iridescenceMapUv:te&&y(E.iridescenceMap.channel),iridescenceThicknessMapUv:ee&&y(E.iridescenceThicknessMap.channel),sheenColorMapUv:$t&&y(E.sheenColorMap.channel),sheenRoughnessMapUv:Gt&&y(E.sheenRoughnessMap.channel),specularMapUv:Ft&&y(E.specularMap.channel),specularColorMapUv:Dt&&y(E.specularColorMap.channel),specularIntensityMapUv:V&&y(E.specularIntensityMap.channel),transmissionMapUv:yt&&y(E.transmissionMap.channel),thicknessMapUv:Nt&&y(E.thicknessMap.channel),alphaMapUv:z&&y(E.alphaMap.channel),vertexTangents:!!q.attributes.tangent&&(zt||st),vertexColors:E.vertexColors,vertexAlphas:E.vertexColors===!0&&!!q.attributes.color&&q.attributes.color.itemSize===4,pointsUvs:U.isPoints===!0&&!!q.attributes.uv&&(Ut||z),fog:!!O,useFog:E.fog===!0,fogExp2:!!O&&O.isFogExp2,flatShading:E.flatShading===!0,sizeAttenuation:E.sizeAttenuation===!0,logarithmicDepthBuffer:_,skinning:U.isSkinnedMesh===!0,morphTargets:q.morphAttributes.position!==void 0,morphNormals:q.morphAttributes.normal!==void 0,morphColors:q.morphAttributes.color!==void 0,morphTargetsCount:$,morphTextureStride:Tt,numDirLights:w.directional.length,numPointLights:w.point.length,numSpotLights:w.spot.length,numSpotLightMaps:w.spotLightMap.length,numRectAreaLights:w.rectArea.length,numHemiLights:w.hemi.length,numDirLightShadows:w.directionalShadowMap.length,numPointLightShadows:w.pointShadowMap.length,numSpotLightShadows:w.spotShadowMap.length,numSpotLightShadowsWithMaps:w.numSpotLightShadowsWithMaps,numLightProbes:w.numLightProbes,numClippingPlanes:c.numPlanes,numClipIntersection:c.numIntersection,dithering:E.dithering,shadowMapEnabled:n.shadowMap.enabled&&J.length>0,shadowMapType:n.shadowMap.type,toneMapping:Yt,useLegacyLights:n._useLegacyLights,decodeVideoTexture:Ut&&E.map.isVideoTexture===!0&&me.getTransfer(E.map.colorSpace)===xe,premultipliedAlpha:E.premultipliedAlpha,doubleSided:E.side===We,flipSided:E.side===nn,useDepthPacking:E.depthPacking>=0,depthPacking:E.depthPacking||0,index0AttributeName:E.index0AttributeName,extensionDerivatives:Ht&&E.extensions.derivatives===!0,extensionFragDepth:Ht&&E.extensions.fragDepth===!0,extensionDrawBuffers:Ht&&E.extensions.drawBuffers===!0,extensionShaderTextureLOD:Ht&&E.extensions.shaderTextureLOD===!0,extensionClipCullDistance:Ht&&E.extensions.clipCullDistance===!0&&i.has("WEBGL_clip_cull_distance"),extensionMultiDraw:Ht&&E.extensions.multiDraw===!0&&i.has("WEBGL_multi_draw"),rendererExtensionFragDepth:m||i.has("EXT_frag_depth"),rendererExtensionDrawBuffers:m||i.has("WEBGL_draw_buffers"),rendererExtensionShaderTextureLod:m||i.has("EXT_shader_texture_lod"),rendererExtensionParallelShaderCompile:i.has("KHR_parallel_shader_compile"),customProgramCacheKey:E.customProgramCacheKey()};return ue.vertexUv1s=f.has(1),ue.vertexUv2s=f.has(2),ue.vertexUv3s=f.has(3),f.clear(),ue}function L(E){let w=[];if(E.shaderID?w.push(E.shaderID):(w.push(E.customVertexShaderID),w.push(E.customFragmentShaderID)),E.defines!==void 0)for(let J in E.defines)w.push(J),w.push(E.defines[J]);return E.isRawShaderMaterial===!1&&(S(w,E),I(w,E),w.push(n.outputColorSpace)),w.push(E.customProgramCacheKey),w.join()}function S(E,w){E.push(w.precision),E.push(w.outputColorSpace),E.push(w.envMapMode),E.push(w.envMapCubeUVHeight),E.push(w.mapUv),E.push(w.alphaMapUv),E.push(w.lightMapUv),E.push(w.aoMapUv),E.push(w.bumpMapUv),E.push(w.normalMapUv),E.push(w.displacementMapUv),E.push(w.emissiveMapUv),E.push(w.metalnessMapUv),E.push(w.roughnessMapUv),E.push(w.anisotropyMapUv),E.push(w.clearcoatMapUv),E.push(w.clearcoatNormalMapUv),E.push(w.clearcoatRoughnessMapUv),E.push(w.iridescenceMapUv),E.push(w.iridescenceThicknessMapUv),E.push(w.sheenColorMapUv),E.push(w.sheenRoughnessMapUv),E.push(w.specularMapUv),E.push(w.specularColorMapUv),E.push(w.specularIntensityMapUv),E.push(w.transmissionMapUv),E.push(w.thicknessMapUv),E.push(w.combine),E.push(w.fogExp2),E.push(w.sizeAttenuation),E.push(w.morphTargetsCount),E.push(w.morphAttributeCount),E.push(w.numDirLights),E.push(w.numPointLights),E.push(w.numSpotLights),E.push(w.numSpotLightMaps),E.push(w.numHemiLights),E.push(w.numRectAreaLights),E.push(w.numDirLightShadows),E.push(w.numPointLightShadows),E.push(w.numSpotLightShadows),E.push(w.numSpotLightShadowsWithMaps),E.push(w.numLightProbes),E.push(w.shadowMapType),E.push(w.toneMapping),E.push(w.numClippingPlanes),E.push(w.numClipIntersection),E.push(w.depthPacking)}function I(E,w){l.disableAll(),w.isWebGL2&&l.enable(0),w.supportsVertexTextures&&l.enable(1),w.instancing&&l.enable(2),w.instancingColor&&l.enable(3),w.matcap&&l.enable(4),w.envMap&&l.enable(5),w.normalMapObjectSpace&&l.enable(6),w.normalMapTangentSpace&&l.enable(7),w.clearcoat&&l.enable(8),w.iridescence&&l.enable(9),w.alphaTest&&l.enable(10),w.vertexColors&&l.enable(11),w.vertexAlphas&&l.enable(12),w.vertexUv1s&&l.enable(13),w.vertexUv2s&&l.enable(14),w.vertexUv3s&&l.enable(15),w.vertexTangents&&l.enable(16),w.anisotropy&&l.enable(17),w.alphaHash&&l.enable(18),w.batching&&l.enable(19),E.push(l.mask),l.disableAll(),w.fog&&l.enable(0),w.useFog&&l.enable(1),w.flatShading&&l.enable(2),w.logarithmicDepthBuffer&&l.enable(3),w.skinning&&l.enable(4),w.morphTargets&&l.enable(5),w.morphNormals&&l.enable(6),w.morphColors&&l.enable(7),w.premultipliedAlpha&&l.enable(8),w.shadowMapEnabled&&l.enable(9),w.useLegacyLights&&l.enable(10),w.doubleSided&&l.enable(11),w.flipSided&&l.enable(12),w.useDepthPacking&&l.enable(13),w.dithering&&l.enable(14),w.transmission&&l.enable(15),w.sheen&&l.enable(16),w.opaque&&l.enable(17),w.pointsUvs&&l.enable(18),w.decodeVideoTexture&&l.enable(19),w.alphaToCoverage&&l.enable(20),E.push(l.mask)}function H(E){let w=T[E.type],J;if(w){let j=En[w];J=Gf.clone(j.uniforms)}else J=E.uniforms;return J}function F(E,w){let J;for(let j=0,U=p.length;j<U;j++){let O=p[j];if(O.cacheKey===w){J=O,++J.usedTimes;break}}return J===void 0&&(J=new jg(n,w,E,o),p.push(J)),J}function B(E){if(--E.usedTimes===0){let w=p.indexOf(E);p[w]=p[p.length-1],p.pop(),E.destroy()}}function et(E){u.remove(E)}function ft(){u.dispose()}return{getParameters:x,getProgramCacheKey:L,getUniforms:H,acquireProgram:F,releaseProgram:B,releaseShaderCache:et,programs:p,dispose:ft}}function e0(){let n=new WeakMap;function t(o){let c=n.get(o);return c===void 0&&(c={},n.set(o,c)),c}function e(o){n.delete(o)}function i(o,c,l){n.get(o)[c]=l}function r(){n=new WeakMap}return{get:t,remove:e,update:i,dispose:r}}function n0(n,t){return n.groupOrder!==t.groupOrder?n.groupOrder-t.groupOrder:n.renderOrder!==t.renderOrder?n.renderOrder-t.renderOrder:n.material.id!==t.material.id?n.material.id-t.material.id:n.z!==t.z?n.z-t.z:n.id-t.id}function Vc(n,t){return n.groupOrder!==t.groupOrder?n.groupOrder-t.groupOrder:n.renderOrder!==t.renderOrder?n.renderOrder-t.renderOrder:n.z!==t.z?t.z-n.z:n.id-t.id}function Hc(){let n=[],t=0,e=[],i=[],r=[];function o(){t=0,e.length=0,i.length=0,r.length=0}function c(m,_,v,M,T,y){let x=n[t];return x===void 0?(x={id:m.id,object:m,geometry:_,material:v,groupOrder:M,renderOrder:m.renderOrder,z:T,group:y},n[t]=x):(x.id=m.id,x.object=m,x.geometry=_,x.material=v,x.groupOrder=M,x.renderOrder=m.renderOrder,x.z=T,x.group=y),t++,x}function l(m,_,v,M,T,y){let x=c(m,_,v,M,T,y);v.transmission>0?i.push(x):v.transparent===!0?r.push(x):e.push(x)}function u(m,_,v,M,T,y){let x=c(m,_,v,M,T,y);v.transmission>0?i.unshift(x):v.transparent===!0?r.unshift(x):e.unshift(x)}function f(m,_){e.length>1&&e.sort(m||n0),i.length>1&&i.sort(_||Vc),r.length>1&&r.sort(_||Vc)}function p(){for(let m=t,_=n.length;m<_;m++){let v=n[m];if(v.id===null)break;v.id=null,v.object=null,v.geometry=null,v.material=null,v.group=null}}return{opaque:e,transmissive:i,transparent:r,init:o,push:l,unshift:u,finish:p,sort:f}}function i0(){let n=new WeakMap;function t(i,r){let o=n.get(i),c;return o===void 0?(c=new Hc,n.set(i,[c])):r>=o.length?(c=new Hc,o.push(c)):c=o[r],c}function e(){n=new WeakMap}return{get:t,dispose:e}}function s0(){let n={};return{get:function(t){if(n[t.id]!==void 0)return n[t.id];let e;switch(t.type){case"DirectionalLight":e={direction:new Y,color:new ie};break;case"SpotLight":e={position:new Y,direction:new Y,color:new ie,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case"PointLight":e={position:new Y,color:new ie,distance:0,decay:0};break;case"HemisphereLight":e={direction:new Y,skyColor:new ie,groundColor:new ie};break;case"RectAreaLight":e={color:new ie,position:new Y,halfWidth:new Y,halfHeight:new Y};break}return n[t.id]=e,e}}}function r0(){let n={};return{get:function(t){if(n[t.id]!==void 0)return n[t.id];let e;switch(t.type){case"DirectionalLight":e={shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new bt};break;case"SpotLight":e={shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new bt};break;case"PointLight":e={shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new bt,shadowCameraNear:1,shadowCameraFar:1e3};break}return n[t.id]=e,e}}}var o0=0;function a0(n,t){return(t.castShadow?2:0)-(n.castShadow?2:0)+(t.map?1:0)-(n.map?1:0)}function l0(n,t){let e=new s0,i=r0(),r={version:0,hash:{directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let p=0;p<9;p++)r.probe.push(new Y);let o=new Y,c=new ve,l=new ve;function u(p,m){let _=0,v=0,M=0;for(let J=0;J<9;J++)r.probe[J].set(0,0,0);let T=0,y=0,x=0,L=0,S=0,I=0,H=0,F=0,B=0,et=0,ft=0;p.sort(a0);let E=m===!0?Math.PI:1;for(let J=0,j=p.length;J<j;J++){let U=p[J],O=U.color,q=U.intensity,N=U.distance,P=U.shadow&&U.shadow.map?U.shadow.map.texture:null;if(U.isAmbientLight)_+=O.r*q*E,v+=O.g*q*E,M+=O.b*q*E;else if(U.isLightProbe){for(let W=0;W<9;W++)r.probe[W].addScaledVector(U.sh.coefficients[W],q);ft++}else if(U.isDirectionalLight){let W=e.get(U);if(W.color.copy(U.color).multiplyScalar(U.intensity*E),U.castShadow){let Z=U.shadow,K=i.get(U);K.shadowBias=Z.bias,K.shadowNormalBias=Z.normalBias,K.shadowRadius=Z.radius,K.shadowMapSize=Z.mapSize,r.directionalShadow[T]=K,r.directionalShadowMap[T]=P,r.directionalShadowMatrix[T]=U.shadow.matrix,I++}r.directional[T]=W,T++}else if(U.isSpotLight){let W=e.get(U);W.position.setFromMatrixPosition(U.matrixWorld),W.color.copy(O).multiplyScalar(q*E),W.distance=N,W.coneCos=Math.cos(U.angle),W.penumbraCos=Math.cos(U.angle*(1-U.penumbra)),W.decay=U.decay,r.spot[x]=W;let Z=U.shadow;if(U.map&&(r.spotLightMap[B]=U.map,B++,Z.updateMatrices(U),U.castShadow&&et++),r.spotLightMatrix[x]=Z.matrix,U.castShadow){let K=i.get(U);K.shadowBias=Z.bias,K.shadowNormalBias=Z.normalBias,K.shadowRadius=Z.radius,K.shadowMapSize=Z.mapSize,r.spotShadow[x]=K,r.spotShadowMap[x]=P,F++}x++}else if(U.isRectAreaLight){let W=e.get(U);W.color.copy(O).multiplyScalar(q),W.halfWidth.set(U.width*.5,0,0),W.halfHeight.set(0,U.height*.5,0),r.rectArea[L]=W,L++}else if(U.isPointLight){let W=e.get(U);if(W.color.copy(U.color).multiplyScalar(U.intensity*E),W.distance=U.distance,W.decay=U.decay,U.castShadow){let Z=U.shadow,K=i.get(U);K.shadowBias=Z.bias,K.shadowNormalBias=Z.normalBias,K.shadowRadius=Z.radius,K.shadowMapSize=Z.mapSize,K.shadowCameraNear=Z.camera.near,K.shadowCameraFar=Z.camera.far,r.pointShadow[y]=K,r.pointShadowMap[y]=P,r.pointShadowMatrix[y]=U.shadow.matrix,H++}r.point[y]=W,y++}else if(U.isHemisphereLight){let W=e.get(U);W.skyColor.copy(U.color).multiplyScalar(q*E),W.groundColor.copy(U.groundColor).multiplyScalar(q*E),r.hemi[S]=W,S++}}L>0&&(t.isWebGL2?n.has("OES_texture_float_linear")===!0?(r.rectAreaLTC1=Rt.LTC_FLOAT_1,r.rectAreaLTC2=Rt.LTC_FLOAT_2):(r.rectAreaLTC1=Rt.LTC_HALF_1,r.rectAreaLTC2=Rt.LTC_HALF_2):n.has("OES_texture_float_linear")===!0?(r.rectAreaLTC1=Rt.LTC_FLOAT_1,r.rectAreaLTC2=Rt.LTC_FLOAT_2):n.has("OES_texture_half_float_linear")===!0?(r.rectAreaLTC1=Rt.LTC_HALF_1,r.rectAreaLTC2=Rt.LTC_HALF_2):console.error("THREE.WebGLRenderer: Unable to use RectAreaLight. Missing WebGL extensions.")),r.ambient[0]=_,r.ambient[1]=v,r.ambient[2]=M;let w=r.hash;(w.directionalLength!==T||w.pointLength!==y||w.spotLength!==x||w.rectAreaLength!==L||w.hemiLength!==S||w.numDirectionalShadows!==I||w.numPointShadows!==H||w.numSpotShadows!==F||w.numSpotMaps!==B||w.numLightProbes!==ft)&&(r.directional.length=T,r.spot.length=x,r.rectArea.length=L,r.point.length=y,r.hemi.length=S,r.directionalShadow.length=I,r.directionalShadowMap.length=I,r.pointShadow.length=H,r.pointShadowMap.length=H,r.spotShadow.length=F,r.spotShadowMap.length=F,r.directionalShadowMatrix.length=I,r.pointShadowMatrix.length=H,r.spotLightMatrix.length=F+B-et,r.spotLightMap.length=B,r.numSpotLightShadowsWithMaps=et,r.numLightProbes=ft,w.directionalLength=T,w.pointLength=y,w.spotLength=x,w.rectAreaLength=L,w.hemiLength=S,w.numDirectionalShadows=I,w.numPointShadows=H,w.numSpotShadows=F,w.numSpotMaps=B,w.numLightProbes=ft,r.version=o0++)}function f(p,m){let _=0,v=0,M=0,T=0,y=0,x=m.matrixWorldInverse;for(let L=0,S=p.length;L<S;L++){let I=p[L];if(I.isDirectionalLight){let H=r.directional[_];H.direction.setFromMatrixPosition(I.matrixWorld),o.setFromMatrixPosition(I.target.matrixWorld),H.direction.sub(o),H.direction.transformDirection(x),_++}else if(I.isSpotLight){let H=r.spot[M];H.position.setFromMatrixPosition(I.matrixWorld),H.position.applyMatrix4(x),H.direction.setFromMatrixPosition(I.matrixWorld),o.setFromMatrixPosition(I.target.matrixWorld),H.direction.sub(o),H.direction.transformDirection(x),M++}else if(I.isRectAreaLight){let H=r.rectArea[T];H.position.setFromMatrixPosition(I.matrixWorld),H.position.applyMatrix4(x),l.identity(),c.copy(I.matrixWorld),c.premultiply(x),l.extractRotation(c),H.halfWidth.set(I.width*.5,0,0),H.halfHeight.set(0,I.height*.5,0),H.halfWidth.applyMatrix4(l),H.halfHeight.applyMatrix4(l),T++}else if(I.isPointLight){let H=r.point[v];H.position.setFromMatrixPosition(I.matrixWorld),H.position.applyMatrix4(x),v++}else if(I.isHemisphereLight){let H=r.hemi[y];H.direction.setFromMatrixPosition(I.matrixWorld),H.direction.transformDirection(x),y++}}}return{setup:u,setupView:f,state:r}}function Gc(n,t){let e=new l0(n,t),i=[],r=[];function o(){i.length=0,r.length=0}function c(m){i.push(m)}function l(m){r.push(m)}function u(m){e.setup(i,m)}function f(m){e.setupView(i,m)}return{init:o,state:{lightsArray:i,shadowsArray:r,lights:e},setupLights:u,setupLightsView:f,pushLight:c,pushShadow:l}}function c0(n,t){let e=new WeakMap;function i(o,c=0){let l=e.get(o),u;return l===void 0?(u=new Gc(n,t),e.set(o,[u])):c>=l.length?(u=new Gc(n,t),l.push(u)):u=l[c],u}function r(){e=new WeakMap}return{get:i,dispose:r}}var wa=class extends ii{constructor(t){super(),this.isMeshDepthMaterial=!0,this.type="MeshDepthMaterial",this.depthPacking=nf,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(t)}copy(t){return super.copy(t),this.depthPacking=t.depthPacking,this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this}},Aa=class extends ii{constructor(t){super(),this.isMeshDistanceMaterial=!0,this.type="MeshDistanceMaterial",this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(t)}copy(t){return super.copy(t),this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this}},h0=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,u0=`uniform sampler2D shadow_pass;
uniform vec2 resolution;
uniform float radius;
#include <packing>
void main() {
	const float samples = float( VSM_SAMPLES );
	float mean = 0.0;
	float squared_mean = 0.0;
	float uvStride = samples <= 1.0 ? 0.0 : 2.0 / ( samples - 1.0 );
	float uvStart = samples <= 1.0 ? 0.0 : - 1.0;
	for ( float i = 0.0; i < samples; i ++ ) {
		float uvOffset = uvStart + i * uvStride;
		#ifdef HORIZONTAL_PASS
			vec2 distribution = unpackRGBATo2Half( texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( uvOffset, 0.0 ) * radius ) / resolution ) );
			mean += distribution.x;
			squared_mean += distribution.y * distribution.y + distribution.x * distribution.x;
		#else
			float depth = unpackRGBAToDepth( texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( 0.0, uvOffset ) * radius ) / resolution ) );
			mean += depth;
			squared_mean += depth * depth;
		#endif
	}
	mean = mean / samples;
	squared_mean = squared_mean / samples;
	float std_dev = sqrt( squared_mean - mean * mean );
	gl_FragColor = pack2HalfToRGBA( vec2( mean, std_dev ) );
}`;function f0(n,t,e){let i=new zs,r=new bt,o=new bt,c=new ke,l=new wa({depthPacking:sf}),u=new Aa,f={},p=e.maxTextureSize,m={[ei]:nn,[nn]:ei,[We]:We},_=new An({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new bt},radius:{value:4}},vertexShader:h0,fragmentShader:u0}),v=_.clone();v.defines.HORIZONTAL_PASS=1;let M=new Ie;M.setAttribute("position",new we(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));let T=new Ae(M,_),y=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=nh;let x=this.type;this.render=function(F,B,et){if(y.enabled===!1||y.autoUpdate===!1&&y.needsUpdate===!1||F.length===0)return;let ft=n.getRenderTarget(),E=n.getActiveCubeFace(),w=n.getActiveMipmapLevel(),J=n.state;J.setBlending(jn),J.buffers.color.setClear(1,1,1,1),J.buffers.depth.setTest(!0),J.setScissorTest(!1);let j=x!==Bn&&this.type===Bn,U=x===Bn&&this.type!==Bn;for(let O=0,q=F.length;O<q;O++){let N=F[O],P=N.shadow;if(P===void 0){console.warn("THREE.WebGLShadowMap:",N,"has no shadow.");continue}if(P.autoUpdate===!1&&P.needsUpdate===!1)continue;r.copy(P.mapSize);let W=P.getFrameExtents();if(r.multiply(W),o.copy(P.mapSize),(r.x>p||r.y>p)&&(r.x>p&&(o.x=Math.floor(p/W.x),r.x=o.x*W.x,P.mapSize.x=o.x),r.y>p&&(o.y=Math.floor(p/W.y),r.y=o.y*W.y,P.mapSize.y=o.y)),P.map===null||j===!0||U===!0){let K=this.type!==Bn?{minFilter:Ke,magFilter:Ke}:{};P.map!==null&&P.map.dispose(),P.map=new Gn(r.x,r.y,K),P.map.texture.name=N.name+".shadowMap",P.camera.updateProjectionMatrix()}n.setRenderTarget(P.map),n.clear();let Z=P.getViewportCount();for(let K=0;K<Z;K++){let $=P.getViewport(K);c.set(o.x*$.x,o.y*$.y,o.x*$.z,o.y*$.w),J.viewport(c),P.updateMatrices(N,K),i=P.getFrustum(),I(B,et,P.camera,N,this.type)}P.isPointLightShadow!==!0&&this.type===Bn&&L(P,et),P.needsUpdate=!1}x=this.type,y.needsUpdate=!1,n.setRenderTarget(ft,E,w)};function L(F,B){let et=t.update(T);_.defines.VSM_SAMPLES!==F.blurSamples&&(_.defines.VSM_SAMPLES=F.blurSamples,v.defines.VSM_SAMPLES=F.blurSamples,_.needsUpdate=!0,v.needsUpdate=!0),F.mapPass===null&&(F.mapPass=new Gn(r.x,r.y)),_.uniforms.shadow_pass.value=F.map.texture,_.uniforms.resolution.value=F.mapSize,_.uniforms.radius.value=F.radius,n.setRenderTarget(F.mapPass),n.clear(),n.renderBufferDirect(B,null,et,_,T,null),v.uniforms.shadow_pass.value=F.mapPass.texture,v.uniforms.resolution.value=F.mapSize,v.uniforms.radius.value=F.radius,n.setRenderTarget(F.map),n.clear(),n.renderBufferDirect(B,null,et,v,T,null)}function S(F,B,et,ft){let E=null,w=et.isPointLight===!0?F.customDistanceMaterial:F.customDepthMaterial;if(w!==void 0)E=w;else if(E=et.isPointLight===!0?u:l,n.localClippingEnabled&&B.clipShadows===!0&&Array.isArray(B.clippingPlanes)&&B.clippingPlanes.length!==0||B.displacementMap&&B.displacementScale!==0||B.alphaMap&&B.alphaTest>0||B.map&&B.alphaTest>0){let J=E.uuid,j=B.uuid,U=f[J];U===void 0&&(U={},f[J]=U);let O=U[j];O===void 0&&(O=E.clone(),U[j]=O,B.addEventListener("dispose",H)),E=O}if(E.visible=B.visible,E.wireframe=B.wireframe,ft===Bn?E.side=B.shadowSide!==null?B.shadowSide:B.side:E.side=B.shadowSide!==null?B.shadowSide:m[B.side],E.alphaMap=B.alphaMap,E.alphaTest=B.alphaTest,E.map=B.map,E.clipShadows=B.clipShadows,E.clippingPlanes=B.clippingPlanes,E.clipIntersection=B.clipIntersection,E.displacementMap=B.displacementMap,E.displacementScale=B.displacementScale,E.displacementBias=B.displacementBias,E.wireframeLinewidth=B.wireframeLinewidth,E.linewidth=B.linewidth,et.isPointLight===!0&&E.isMeshDistanceMaterial===!0){let J=n.properties.get(E);J.light=et}return E}function I(F,B,et,ft,E){if(F.visible===!1)return;if(F.layers.test(B.layers)&&(F.isMesh||F.isLine||F.isPoints)&&(F.castShadow||F.receiveShadow&&E===Bn)&&(!F.frustumCulled||i.intersectsObject(F))){F.modelViewMatrix.multiplyMatrices(et.matrixWorldInverse,F.matrixWorld);let j=t.update(F),U=F.material;if(Array.isArray(U)){let O=j.groups;for(let q=0,N=O.length;q<N;q++){let P=O[q],W=U[P.materialIndex];if(W&&W.visible){let Z=S(F,W,ft,E);F.onBeforeShadow(n,F,B,et,j,Z,P),n.renderBufferDirect(et,null,j,Z,F,P),F.onAfterShadow(n,F,B,et,j,Z,P)}}}else if(U.visible){let O=S(F,U,ft,E);F.onBeforeShadow(n,F,B,et,j,O,null),n.renderBufferDirect(et,null,j,O,F,null),F.onAfterShadow(n,F,B,et,j,O,null)}}let J=F.children;for(let j=0,U=J.length;j<U;j++)I(J[j],B,et,ft,E)}function H(F){F.target.removeEventListener("dispose",H);for(let et in f){let ft=f[et],E=F.target.uuid;E in ft&&(ft[E].dispose(),delete ft[E])}}}function d0(n,t,e){let i=e.isWebGL2;function r(){let z=!1,Et=new ke,Mt=null,Ht=new ke(0,0,0,0);return{setMask:function(Yt){Mt!==Yt&&!z&&(n.colorMask(Yt,Yt,Yt,Yt),Mt=Yt)},setLocked:function(Yt){z=Yt},setClear:function(Yt,ue,ae,pe,Re){Re===!0&&(Yt*=pe,ue*=pe,ae*=pe),Et.set(Yt,ue,ae,pe),Ht.equals(Et)===!1&&(n.clearColor(Yt,ue,ae,pe),Ht.copy(Et))},reset:function(){z=!1,Mt=null,Ht.set(-1,0,0,0)}}}function o(){let z=!1,Et=null,Mt=null,Ht=null;return{setTest:function(Yt){Yt?wt(n.DEPTH_TEST):kt(n.DEPTH_TEST)},setMask:function(Yt){Et!==Yt&&!z&&(n.depthMask(Yt),Et=Yt)},setFunc:function(Yt){if(Mt!==Yt){switch(Yt){case Du:n.depthFunc(n.NEVER);break;case Nu:n.depthFunc(n.ALWAYS);break;case Ou:n.depthFunc(n.LESS);break;case Dr:n.depthFunc(n.LEQUAL);break;case Uu:n.depthFunc(n.EQUAL);break;case Fu:n.depthFunc(n.GEQUAL);break;case Bu:n.depthFunc(n.GREATER);break;case zu:n.depthFunc(n.NOTEQUAL);break;default:n.depthFunc(n.LEQUAL)}Mt=Yt}},setLocked:function(Yt){z=Yt},setClear:function(Yt){Ht!==Yt&&(n.clearDepth(Yt),Ht=Yt)},reset:function(){z=!1,Et=null,Mt=null,Ht=null}}}function c(){let z=!1,Et=null,Mt=null,Ht=null,Yt=null,ue=null,ae=null,pe=null,Re=null;return{setTest:function(fe){z||(fe?wt(n.STENCIL_TEST):kt(n.STENCIL_TEST))},setMask:function(fe){Et!==fe&&!z&&(n.stencilMask(fe),Et=fe)},setFunc:function(fe,be,He){(Mt!==fe||Ht!==be||Yt!==He)&&(n.stencilFunc(fe,be,He),Mt=fe,Ht=be,Yt=He)},setOp:function(fe,be,He){(ue!==fe||ae!==be||pe!==He)&&(n.stencilOp(fe,be,He),ue=fe,ae=be,pe=He)},setLocked:function(fe){z=fe},setClear:function(fe){Re!==fe&&(n.clearStencil(fe),Re=fe)},reset:function(){z=!1,Et=null,Mt=null,Ht=null,Yt=null,ue=null,ae=null,pe=null,Re=null}}}let l=new r,u=new o,f=new c,p=new WeakMap,m=new WeakMap,_={},v={},M=new WeakMap,T=[],y=null,x=!1,L=null,S=null,I=null,H=null,F=null,B=null,et=null,ft=new ie(0,0,0),E=0,w=!1,J=null,j=null,U=null,O=null,q=null,N=n.getParameter(n.MAX_COMBINED_TEXTURE_IMAGE_UNITS),P=!1,W=0,Z=n.getParameter(n.VERSION);Z.indexOf("WebGL")!==-1?(W=parseFloat(/^WebGL (\d)/.exec(Z)[1]),P=W>=1):Z.indexOf("OpenGL ES")!==-1&&(W=parseFloat(/^OpenGL ES (\d)/.exec(Z)[1]),P=W>=2);let K=null,$={},Tt=n.getParameter(n.SCISSOR_BOX),nt=n.getParameter(n.VIEWPORT),dt=new ke().fromArray(Tt),mt=new ke().fromArray(nt);function At(z,Et,Mt,Ht){let Yt=new Uint8Array(4),ue=n.createTexture();n.bindTexture(z,ue),n.texParameteri(z,n.TEXTURE_MIN_FILTER,n.NEAREST),n.texParameteri(z,n.TEXTURE_MAG_FILTER,n.NEAREST);for(let ae=0;ae<Mt;ae++)i&&(z===n.TEXTURE_3D||z===n.TEXTURE_2D_ARRAY)?n.texImage3D(Et,0,n.RGBA,1,1,Ht,0,n.RGBA,n.UNSIGNED_BYTE,Yt):n.texImage2D(Et+ae,0,n.RGBA,1,1,0,n.RGBA,n.UNSIGNED_BYTE,Yt);return ue}let Pt={};Pt[n.TEXTURE_2D]=At(n.TEXTURE_2D,n.TEXTURE_2D,1),Pt[n.TEXTURE_CUBE_MAP]=At(n.TEXTURE_CUBE_MAP,n.TEXTURE_CUBE_MAP_POSITIVE_X,6),i&&(Pt[n.TEXTURE_2D_ARRAY]=At(n.TEXTURE_2D_ARRAY,n.TEXTURE_2D_ARRAY,1,1),Pt[n.TEXTURE_3D]=At(n.TEXTURE_3D,n.TEXTURE_3D,1,1)),l.setClear(0,0,0,1),u.setClear(1),f.setClear(0),wt(n.DEPTH_TEST),u.setFunc(Dr),It(!1),R(vl),wt(n.CULL_FACE),ht(jn);function wt(z){_[z]!==!0&&(n.enable(z),_[z]=!0)}function kt(z){_[z]!==!1&&(n.disable(z),_[z]=!1)}function Ut(z,Et){return v[z]!==Et?(n.bindFramebuffer(z,Et),v[z]=Et,i&&(z===n.DRAW_FRAMEBUFFER&&(v[n.FRAMEBUFFER]=Et),z===n.FRAMEBUFFER&&(v[n.DRAW_FRAMEBUFFER]=Et)),!0):!1}function k(z,Et){let Mt=T,Ht=!1;if(z)if(Mt=M.get(Et),Mt===void 0&&(Mt=[],M.set(Et,Mt)),z.isWebGLMultipleRenderTargets){let Yt=z.texture;if(Mt.length!==Yt.length||Mt[0]!==n.COLOR_ATTACHMENT0){for(let ue=0,ae=Yt.length;ue<ae;ue++)Mt[ue]=n.COLOR_ATTACHMENT0+ue;Mt.length=Yt.length,Ht=!0}}else Mt[0]!==n.COLOR_ATTACHMENT0&&(Mt[0]=n.COLOR_ATTACHMENT0,Ht=!0);else Mt[0]!==n.BACK&&(Mt[0]=n.BACK,Ht=!0);Ht&&(e.isWebGL2?n.drawBuffers(Mt):t.get("WEBGL_draw_buffers").drawBuffersWEBGL(Mt))}function St(z){return y!==z?(n.useProgram(z),y=z,!0):!1}let ct={[di]:n.FUNC_ADD,[yu]:n.FUNC_SUBTRACT,[xu]:n.FUNC_REVERSE_SUBTRACT};if(i)ct[Tl]=n.MIN,ct[El]=n.MAX;else{let z=t.get("EXT_blend_minmax");z!==null&&(ct[Tl]=z.MIN_EXT,ct[El]=z.MAX_EXT)}let vt={[vu]:n.ZERO,[Mu]:n.ONE,[Su]:n.SRC_COLOR,[la]:n.SRC_ALPHA,[Pu]:n.SRC_ALPHA_SATURATE,[wu]:n.DST_COLOR,[Tu]:n.DST_ALPHA,[bu]:n.ONE_MINUS_SRC_COLOR,[ca]:n.ONE_MINUS_SRC_ALPHA,[Au]:n.ONE_MINUS_DST_COLOR,[Eu]:n.ONE_MINUS_DST_ALPHA,[Cu]:n.CONSTANT_COLOR,[Iu]:n.ONE_MINUS_CONSTANT_COLOR,[Ru]:n.CONSTANT_ALPHA,[Lu]:n.ONE_MINUS_CONSTANT_ALPHA};function ht(z,Et,Mt,Ht,Yt,ue,ae,pe,Re,fe){if(z===jn){x===!0&&(kt(n.BLEND),x=!1);return}if(x===!1&&(wt(n.BLEND),x=!0),z!==_u){if(z!==L||fe!==w){if((S!==di||F!==di)&&(n.blendEquation(n.FUNC_ADD),S=di,F=di),fe)switch(z){case es:n.blendFuncSeparate(n.ONE,n.ONE_MINUS_SRC_ALPHA,n.ONE,n.ONE_MINUS_SRC_ALPHA);break;case Ml:n.blendFunc(n.ONE,n.ONE);break;case Sl:n.blendFuncSeparate(n.ZERO,n.ONE_MINUS_SRC_COLOR,n.ZERO,n.ONE);break;case bl:n.blendFuncSeparate(n.ZERO,n.SRC_COLOR,n.ZERO,n.SRC_ALPHA);break;default:console.error("THREE.WebGLState: Invalid blending: ",z);break}else switch(z){case es:n.blendFuncSeparate(n.SRC_ALPHA,n.ONE_MINUS_SRC_ALPHA,n.ONE,n.ONE_MINUS_SRC_ALPHA);break;case Ml:n.blendFunc(n.SRC_ALPHA,n.ONE);break;case Sl:n.blendFuncSeparate(n.ZERO,n.ONE_MINUS_SRC_COLOR,n.ZERO,n.ONE);break;case bl:n.blendFunc(n.ZERO,n.SRC_COLOR);break;default:console.error("THREE.WebGLState: Invalid blending: ",z);break}I=null,H=null,B=null,et=null,ft.set(0,0,0),E=0,L=z,w=fe}return}Yt=Yt||Et,ue=ue||Mt,ae=ae||Ht,(Et!==S||Yt!==F)&&(n.blendEquationSeparate(ct[Et],ct[Yt]),S=Et,F=Yt),(Mt!==I||Ht!==H||ue!==B||ae!==et)&&(n.blendFuncSeparate(vt[Mt],vt[Ht],vt[ue],vt[ae]),I=Mt,H=Ht,B=ue,et=ae),(pe.equals(ft)===!1||Re!==E)&&(n.blendColor(pe.r,pe.g,pe.b,Re),ft.copy(pe),E=Re),L=z,w=!1}function zt(z,Et){z.side===We?kt(n.CULL_FACE):wt(n.CULL_FACE);let Mt=z.side===nn;Et&&(Mt=!Mt),It(Mt),z.blending===es&&z.transparent===!1?ht(jn):ht(z.blending,z.blendEquation,z.blendSrc,z.blendDst,z.blendEquationAlpha,z.blendSrcAlpha,z.blendDstAlpha,z.blendColor,z.blendAlpha,z.premultipliedAlpha),u.setFunc(z.depthFunc),u.setTest(z.depthTest),u.setMask(z.depthWrite),l.setMask(z.colorWrite);let Ht=z.stencilWrite;f.setTest(Ht),Ht&&(f.setMask(z.stencilWriteMask),f.setFunc(z.stencilFunc,z.stencilRef,z.stencilFuncMask),f.setOp(z.stencilFail,z.stencilZFail,z.stencilZPass)),Q(z.polygonOffset,z.polygonOffsetFactor,z.polygonOffsetUnits),z.alphaToCoverage===!0?wt(n.SAMPLE_ALPHA_TO_COVERAGE):kt(n.SAMPLE_ALPHA_TO_COVERAGE)}function It(z){J!==z&&(z?n.frontFace(n.CW):n.frontFace(n.CCW),J=z)}function R(z){z!==pu?(wt(n.CULL_FACE),z!==j&&(z===vl?n.cullFace(n.BACK):z===mu?n.cullFace(n.FRONT):n.cullFace(n.FRONT_AND_BACK))):kt(n.CULL_FACE),j=z}function A(z){z!==U&&(P&&n.lineWidth(z),U=z)}function Q(z,Et,Mt){z?(wt(n.POLYGON_OFFSET_FILL),(O!==Et||q!==Mt)&&(n.polygonOffset(Et,Mt),O=Et,q=Mt)):kt(n.POLYGON_OFFSET_FILL)}function st(z){z?wt(n.SCISSOR_TEST):kt(n.SCISSOR_TEST)}function at(z){z===void 0&&(z=n.TEXTURE0+N-1),K!==z&&(n.activeTexture(z),K=z)}function ut(z,Et,Mt){Mt===void 0&&(K===null?Mt=n.TEXTURE0+N-1:Mt=K);let Ht=$[Mt];Ht===void 0&&(Ht={type:void 0,texture:void 0},$[Mt]=Ht),(Ht.type!==z||Ht.texture!==Et)&&(K!==Mt&&(n.activeTexture(Mt),K=Mt),n.bindTexture(z,Et||Pt[z]),Ht.type=z,Ht.texture=Et)}function Lt(){let z=$[K];z!==void 0&&z.type!==void 0&&(n.bindTexture(z.type,null),z.type=void 0,z.texture=void 0)}function _t(){try{n.compressedTexImage2D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function Ct(){try{n.compressedTexImage3D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function Vt(){try{n.texSubImage2D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function qt(){try{n.texSubImage3D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function gt(){try{n.compressedTexSubImage2D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function te(){try{n.compressedTexSubImage3D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function ee(){try{n.texStorage2D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function $t(){try{n.texStorage3D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function Gt(){try{n.texImage2D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function Ft(){try{n.texImage3D.apply(n,arguments)}catch(z){console.error("THREE.WebGLState:",z)}}function Dt(z){dt.equals(z)===!1&&(n.scissor(z.x,z.y,z.z,z.w),dt.copy(z))}function V(z){mt.equals(z)===!1&&(n.viewport(z.x,z.y,z.z,z.w),mt.copy(z))}function yt(z,Et){let Mt=m.get(Et);Mt===void 0&&(Mt=new WeakMap,m.set(Et,Mt));let Ht=Mt.get(z);Ht===void 0&&(Ht=n.getUniformBlockIndex(Et,z.name),Mt.set(z,Ht))}function Nt(z,Et){let Ht=m.get(Et).get(z);p.get(Et)!==Ht&&(n.uniformBlockBinding(Et,Ht,z.__bindingPointIndex),p.set(Et,Ht))}function Xt(){n.disable(n.BLEND),n.disable(n.CULL_FACE),n.disable(n.DEPTH_TEST),n.disable(n.POLYGON_OFFSET_FILL),n.disable(n.SCISSOR_TEST),n.disable(n.STENCIL_TEST),n.disable(n.SAMPLE_ALPHA_TO_COVERAGE),n.blendEquation(n.FUNC_ADD),n.blendFunc(n.ONE,n.ZERO),n.blendFuncSeparate(n.ONE,n.ZERO,n.ONE,n.ZERO),n.blendColor(0,0,0,0),n.colorMask(!0,!0,!0,!0),n.clearColor(0,0,0,0),n.depthMask(!0),n.depthFunc(n.LESS),n.clearDepth(1),n.stencilMask(4294967295),n.stencilFunc(n.ALWAYS,0,4294967295),n.stencilOp(n.KEEP,n.KEEP,n.KEEP),n.clearStencil(0),n.cullFace(n.BACK),n.frontFace(n.CCW),n.polygonOffset(0,0),n.activeTexture(n.TEXTURE0),n.bindFramebuffer(n.FRAMEBUFFER,null),i===!0&&(n.bindFramebuffer(n.DRAW_FRAMEBUFFER,null),n.bindFramebuffer(n.READ_FRAMEBUFFER,null)),n.useProgram(null),n.lineWidth(1),n.scissor(0,0,n.canvas.width,n.canvas.height),n.viewport(0,0,n.canvas.width,n.canvas.height),_={},K=null,$={},v={},M=new WeakMap,T=[],y=null,x=!1,L=null,S=null,I=null,H=null,F=null,B=null,et=null,ft=new ie(0,0,0),E=0,w=!1,J=null,j=null,U=null,O=null,q=null,dt.set(0,0,n.canvas.width,n.canvas.height),mt.set(0,0,n.canvas.width,n.canvas.height),l.reset(),u.reset(),f.reset()}return{buffers:{color:l,depth:u,stencil:f},enable:wt,disable:kt,bindFramebuffer:Ut,drawBuffers:k,useProgram:St,setBlending:ht,setMaterial:zt,setFlipSided:It,setCullFace:R,setLineWidth:A,setPolygonOffset:Q,setScissorTest:st,activeTexture:at,bindTexture:ut,unbindTexture:Lt,compressedTexImage2D:_t,compressedTexImage3D:Ct,texImage2D:Gt,texImage3D:Ft,updateUBOMapping:yt,uniformBlockBinding:Nt,texStorage2D:ee,texStorage3D:$t,texSubImage2D:Vt,texSubImage3D:qt,compressedTexSubImage2D:gt,compressedTexSubImage3D:te,scissor:Dt,viewport:V,reset:Xt}}function p0(n,t,e,i,r,o,c){let l=r.isWebGL2,u=t.has("WEBGL_multisampled_render_to_texture")?t.get("WEBGL_multisampled_render_to_texture"):null,f=typeof navigator>"u"?!1:/OculusBrowser/g.test(navigator.userAgent),p=new WeakMap,m,_=new WeakMap,v=!1;try{v=typeof OffscreenCanvas<"u"&&new OffscreenCanvas(1,1).getContext("2d")!==null}catch{}function M(R,A){return v?new OffscreenCanvas(R,A):Vr("canvas")}function T(R,A,Q,st){let at=1;if((R.width>st||R.height>st)&&(at=st/Math.max(R.width,R.height)),at<1||A===!0)if(typeof HTMLImageElement<"u"&&R instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&R instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&R instanceof ImageBitmap){let ut=A?kr:Math.floor,Lt=ut(at*R.width),_t=ut(at*R.height);m===void 0&&(m=M(Lt,_t));let Ct=Q?M(Lt,_t):m;return Ct.width=Lt,Ct.height=_t,Ct.getContext("2d").drawImage(R,0,0,Lt,_t),console.warn("THREE.WebGLRenderer: Texture has been resized from ("+R.width+"x"+R.height+") to ("+Lt+"x"+_t+")."),Ct}else return"data"in R&&console.warn("THREE.WebGLRenderer: Image in DataTexture is too big ("+R.width+"x"+R.height+")."),R;return R}function y(R){return ma(R.width)&&ma(R.height)}function x(R){return l?!1:R.wrapS!==yn||R.wrapT!==yn||R.minFilter!==Ke&&R.minFilter!==en}function L(R,A){return R.generateMipmaps&&A&&R.minFilter!==Ke&&R.minFilter!==en}function S(R){n.generateMipmap(R)}function I(R,A,Q,st,at=!1){if(l===!1)return A;if(R!==null){if(n[R]!==void 0)return n[R];console.warn("THREE.WebGLRenderer: Attempt to use non-existing WebGL internal format '"+R+"'")}let ut=A;if(A===n.RED&&(Q===n.FLOAT&&(ut=n.R32F),Q===n.HALF_FLOAT&&(ut=n.R16F),Q===n.UNSIGNED_BYTE&&(ut=n.R8)),A===n.RED_INTEGER&&(Q===n.UNSIGNED_BYTE&&(ut=n.R8UI),Q===n.UNSIGNED_SHORT&&(ut=n.R16UI),Q===n.UNSIGNED_INT&&(ut=n.R32UI),Q===n.BYTE&&(ut=n.R8I),Q===n.SHORT&&(ut=n.R16I),Q===n.INT&&(ut=n.R32I)),A===n.RG&&(Q===n.FLOAT&&(ut=n.RG32F),Q===n.HALF_FLOAT&&(ut=n.RG16F),Q===n.UNSIGNED_BYTE&&(ut=n.RG8)),A===n.RGBA){let Lt=at?Ur:me.getTransfer(st);Q===n.FLOAT&&(ut=n.RGBA32F),Q===n.HALF_FLOAT&&(ut=n.RGBA16F),Q===n.UNSIGNED_BYTE&&(ut=Lt===xe?n.SRGB8_ALPHA8:n.RGBA8),Q===n.UNSIGNED_SHORT_4_4_4_4&&(ut=n.RGBA4),Q===n.UNSIGNED_SHORT_5_5_5_1&&(ut=n.RGB5_A1)}return(ut===n.R16F||ut===n.R32F||ut===n.RG16F||ut===n.RG32F||ut===n.RGBA16F||ut===n.RGBA32F)&&t.get("EXT_color_buffer_float"),ut}function H(R,A,Q){return L(R,Q)===!0||R.isFramebufferTexture&&R.minFilter!==Ke&&R.minFilter!==en?Math.log2(Math.max(A.width,A.height))+1:R.mipmaps!==void 0&&R.mipmaps.length>0?R.mipmaps.length:R.isCompressedTexture&&Array.isArray(R.image)?A.mipmaps.length:1}function F(R){return R===Ke||R===wl||R===Es?n.NEAREST:n.LINEAR}function B(R){let A=R.target;A.removeEventListener("dispose",B),ft(A),A.isVideoTexture&&p.delete(A)}function et(R){let A=R.target;A.removeEventListener("dispose",et),w(A)}function ft(R){let A=i.get(R);if(A.__webglInit===void 0)return;let Q=R.source,st=_.get(Q);if(st){let at=st[A.__cacheKey];at.usedTimes--,at.usedTimes===0&&E(R),Object.keys(st).length===0&&_.delete(Q)}i.remove(R)}function E(R){let A=i.get(R);n.deleteTexture(A.__webglTexture);let Q=R.source,st=_.get(Q);delete st[A.__cacheKey],c.memory.textures--}function w(R){let A=R.texture,Q=i.get(R),st=i.get(A);if(st.__webglTexture!==void 0&&(n.deleteTexture(st.__webglTexture),c.memory.textures--),R.depthTexture&&R.depthTexture.dispose(),R.isWebGLCubeRenderTarget)for(let at=0;at<6;at++){if(Array.isArray(Q.__webglFramebuffer[at]))for(let ut=0;ut<Q.__webglFramebuffer[at].length;ut++)n.deleteFramebuffer(Q.__webglFramebuffer[at][ut]);else n.deleteFramebuffer(Q.__webglFramebuffer[at]);Q.__webglDepthbuffer&&n.deleteRenderbuffer(Q.__webglDepthbuffer[at])}else{if(Array.isArray(Q.__webglFramebuffer))for(let at=0;at<Q.__webglFramebuffer.length;at++)n.deleteFramebuffer(Q.__webglFramebuffer[at]);else n.deleteFramebuffer(Q.__webglFramebuffer);if(Q.__webglDepthbuffer&&n.deleteRenderbuffer(Q.__webglDepthbuffer),Q.__webglMultisampledFramebuffer&&n.deleteFramebuffer(Q.__webglMultisampledFramebuffer),Q.__webglColorRenderbuffer)for(let at=0;at<Q.__webglColorRenderbuffer.length;at++)Q.__webglColorRenderbuffer[at]&&n.deleteRenderbuffer(Q.__webglColorRenderbuffer[at]);Q.__webglDepthRenderbuffer&&n.deleteRenderbuffer(Q.__webglDepthRenderbuffer)}if(R.isWebGLMultipleRenderTargets)for(let at=0,ut=A.length;at<ut;at++){let Lt=i.get(A[at]);Lt.__webglTexture&&(n.deleteTexture(Lt.__webglTexture),c.memory.textures--),i.remove(A[at])}i.remove(A),i.remove(R)}let J=0;function j(){J=0}function U(){let R=J;return R>=r.maxTextures&&console.warn("THREE.WebGLTextures: Trying to use "+R+" texture units while this GPU supports only "+r.maxTextures),J+=1,R}function O(R){let A=[];return A.push(R.wrapS),A.push(R.wrapT),A.push(R.wrapR||0),A.push(R.magFilter),A.push(R.minFilter),A.push(R.anisotropy),A.push(R.internalFormat),A.push(R.format),A.push(R.type),A.push(R.generateMipmaps),A.push(R.premultiplyAlpha),A.push(R.flipY),A.push(R.unpackAlignment),A.push(R.colorSpace),A.join()}function q(R,A){let Q=i.get(R);if(R.isVideoTexture&&zt(R),R.isRenderTargetTexture===!1&&R.version>0&&Q.__version!==R.version){let st=R.image;if(st===null)console.warn("THREE.WebGLRenderer: Texture marked for update but no image data found.");else if(st.complete===!1)console.warn("THREE.WebGLRenderer: Texture marked for update but image is incomplete");else{dt(Q,R,A);return}}e.bindTexture(n.TEXTURE_2D,Q.__webglTexture,n.TEXTURE0+A)}function N(R,A){let Q=i.get(R);if(R.version>0&&Q.__version!==R.version){dt(Q,R,A);return}e.bindTexture(n.TEXTURE_2D_ARRAY,Q.__webglTexture,n.TEXTURE0+A)}function P(R,A){let Q=i.get(R);if(R.version>0&&Q.__version!==R.version){dt(Q,R,A);return}e.bindTexture(n.TEXTURE_3D,Q.__webglTexture,n.TEXTURE0+A)}function W(R,A){let Q=i.get(R);if(R.version>0&&Q.__version!==R.version){mt(Q,R,A);return}e.bindTexture(n.TEXTURE_CUBE_MAP,Q.__webglTexture,n.TEXTURE0+A)}let Z={[fa]:n.REPEAT,[yn]:n.CLAMP_TO_EDGE,[da]:n.MIRRORED_REPEAT},K={[Ke]:n.NEAREST,[wl]:n.NEAREST_MIPMAP_NEAREST,[Es]:n.NEAREST_MIPMAP_LINEAR,[en]:n.LINEAR,[Ao]:n.LINEAR_MIPMAP_NEAREST,[mi]:n.LINEAR_MIPMAP_LINEAR},$={[of]:n.NEVER,[ff]:n.ALWAYS,[af]:n.LESS,[gh]:n.LEQUAL,[lf]:n.EQUAL,[uf]:n.GEQUAL,[cf]:n.GREATER,[hf]:n.NOTEQUAL};function Tt(R,A,Q){if(A.type===kn&&t.has("OES_texture_float_linear")===!1&&(A.magFilter===en||A.magFilter===Ao||A.magFilter===Es||A.magFilter===mi||A.minFilter===en||A.minFilter===Ao||A.minFilter===Es||A.minFilter===mi)&&console.warn("THREE.WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device."),Q?(n.texParameteri(R,n.TEXTURE_WRAP_S,Z[A.wrapS]),n.texParameteri(R,n.TEXTURE_WRAP_T,Z[A.wrapT]),(R===n.TEXTURE_3D||R===n.TEXTURE_2D_ARRAY)&&n.texParameteri(R,n.TEXTURE_WRAP_R,Z[A.wrapR]),n.texParameteri(R,n.TEXTURE_MAG_FILTER,K[A.magFilter]),n.texParameteri(R,n.TEXTURE_MIN_FILTER,K[A.minFilter])):(n.texParameteri(R,n.TEXTURE_WRAP_S,n.CLAMP_TO_EDGE),n.texParameteri(R,n.TEXTURE_WRAP_T,n.CLAMP_TO_EDGE),(R===n.TEXTURE_3D||R===n.TEXTURE_2D_ARRAY)&&n.texParameteri(R,n.TEXTURE_WRAP_R,n.CLAMP_TO_EDGE),(A.wrapS!==yn||A.wrapT!==yn)&&console.warn("THREE.WebGLRenderer: Texture is not power of two. Texture.wrapS and Texture.wrapT should be set to THREE.ClampToEdgeWrapping."),n.texParameteri(R,n.TEXTURE_MAG_FILTER,F(A.magFilter)),n.texParameteri(R,n.TEXTURE_MIN_FILTER,F(A.minFilter)),A.minFilter!==Ke&&A.minFilter!==en&&console.warn("THREE.WebGLRenderer: Texture is not power of two. Texture.minFilter should be set to THREE.NearestFilter or THREE.LinearFilter.")),A.compareFunction&&(n.texParameteri(R,n.TEXTURE_COMPARE_MODE,n.COMPARE_REF_TO_TEXTURE),n.texParameteri(R,n.TEXTURE_COMPARE_FUNC,$[A.compareFunction])),t.has("EXT_texture_filter_anisotropic")===!0){let st=t.get("EXT_texture_filter_anisotropic");if(A.magFilter===Ke||A.minFilter!==Es&&A.minFilter!==mi||A.type===kn&&t.has("OES_texture_float_linear")===!1||l===!1&&A.type===Os&&t.has("OES_texture_half_float_linear")===!1)return;(A.anisotropy>1||i.get(A).__currentAnisotropy)&&(n.texParameterf(R,st.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(A.anisotropy,r.getMaxAnisotropy())),i.get(A).__currentAnisotropy=A.anisotropy)}}function nt(R,A){let Q=!1;R.__webglInit===void 0&&(R.__webglInit=!0,A.addEventListener("dispose",B));let st=A.source,at=_.get(st);at===void 0&&(at={},_.set(st,at));let ut=O(A);if(ut!==R.__cacheKey){at[ut]===void 0&&(at[ut]={texture:n.createTexture(),usedTimes:0},c.memory.textures++,Q=!0),at[ut].usedTimes++;let Lt=at[R.__cacheKey];Lt!==void 0&&(at[R.__cacheKey].usedTimes--,Lt.usedTimes===0&&E(A)),R.__cacheKey=ut,R.__webglTexture=at[ut].texture}return Q}function dt(R,A,Q){let st=n.TEXTURE_2D;(A.isDataArrayTexture||A.isCompressedArrayTexture)&&(st=n.TEXTURE_2D_ARRAY),A.isData3DTexture&&(st=n.TEXTURE_3D);let at=nt(R,A),ut=A.source;e.bindTexture(st,R.__webglTexture,n.TEXTURE0+Q);let Lt=i.get(ut);if(ut.version!==Lt.__version||at===!0){e.activeTexture(n.TEXTURE0+Q);let _t=me.getPrimaries(me.workingColorSpace),Ct=A.colorSpace===un?null:me.getPrimaries(A.colorSpace),Vt=A.colorSpace===un||_t===Ct?n.NONE:n.BROWSER_DEFAULT_WEBGL;n.pixelStorei(n.UNPACK_FLIP_Y_WEBGL,A.flipY),n.pixelStorei(n.UNPACK_PREMULTIPLY_ALPHA_WEBGL,A.premultiplyAlpha),n.pixelStorei(n.UNPACK_ALIGNMENT,A.unpackAlignment),n.pixelStorei(n.UNPACK_COLORSPACE_CONVERSION_WEBGL,Vt);let qt=x(A)&&y(A.image)===!1,gt=T(A.image,qt,!1,r.maxTextureSize);gt=It(A,gt);let te=y(gt)||l,ee=o.convert(A.format,A.colorSpace),$t=o.convert(A.type),Gt=I(A.internalFormat,ee,$t,A.colorSpace,A.isVideoTexture);Tt(st,A,te);let Ft,Dt=A.mipmaps,V=l&&A.isVideoTexture!==!0&&Gt!==uh,yt=Lt.__version===void 0||at===!0,Nt=ut.dataReady,Xt=H(A,gt,te);if(A.isDepthTexture)Gt=n.DEPTH_COMPONENT,l?A.type===kn?Gt=n.DEPTH_COMPONENT32F:A.type===$n?Gt=n.DEPTH_COMPONENT24:A.type===_i?Gt=n.DEPTH24_STENCIL8:Gt=n.DEPTH_COMPONENT16:A.type===kn&&console.error("WebGLRenderer: Floating point depth texture requires WebGL2."),A.format===yi&&Gt===n.DEPTH_COMPONENT&&A.type!==tl&&A.type!==$n&&(console.warn("THREE.WebGLRenderer: Use UnsignedShortType or UnsignedIntType for DepthFormat DepthTexture."),A.type=$n,$t=o.convert(A.type)),A.format===ls&&Gt===n.DEPTH_COMPONENT&&(Gt=n.DEPTH_STENCIL,A.type!==_i&&(console.warn("THREE.WebGLRenderer: Use UnsignedInt248Type for DepthStencilFormat DepthTexture."),A.type=_i,$t=o.convert(A.type))),yt&&(V?e.texStorage2D(n.TEXTURE_2D,1,Gt,gt.width,gt.height):e.texImage2D(n.TEXTURE_2D,0,Gt,gt.width,gt.height,0,ee,$t,null));else if(A.isDataTexture)if(Dt.length>0&&te){V&&yt&&e.texStorage2D(n.TEXTURE_2D,Xt,Gt,Dt[0].width,Dt[0].height);for(let z=0,Et=Dt.length;z<Et;z++)Ft=Dt[z],V?Nt&&e.texSubImage2D(n.TEXTURE_2D,z,0,0,Ft.width,Ft.height,ee,$t,Ft.data):e.texImage2D(n.TEXTURE_2D,z,Gt,Ft.width,Ft.height,0,ee,$t,Ft.data);A.generateMipmaps=!1}else V?(yt&&e.texStorage2D(n.TEXTURE_2D,Xt,Gt,gt.width,gt.height),Nt&&e.texSubImage2D(n.TEXTURE_2D,0,0,0,gt.width,gt.height,ee,$t,gt.data)):e.texImage2D(n.TEXTURE_2D,0,Gt,gt.width,gt.height,0,ee,$t,gt.data);else if(A.isCompressedTexture)if(A.isCompressedArrayTexture){V&&yt&&e.texStorage3D(n.TEXTURE_2D_ARRAY,Xt,Gt,Dt[0].width,Dt[0].height,gt.depth);for(let z=0,Et=Dt.length;z<Et;z++)Ft=Dt[z],A.format!==xn?ee!==null?V?Nt&&e.compressedTexSubImage3D(n.TEXTURE_2D_ARRAY,z,0,0,0,Ft.width,Ft.height,gt.depth,ee,Ft.data,0,0):e.compressedTexImage3D(n.TEXTURE_2D_ARRAY,z,Gt,Ft.width,Ft.height,gt.depth,0,Ft.data,0,0):console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()"):V?Nt&&e.texSubImage3D(n.TEXTURE_2D_ARRAY,z,0,0,0,Ft.width,Ft.height,gt.depth,ee,$t,Ft.data):e.texImage3D(n.TEXTURE_2D_ARRAY,z,Gt,Ft.width,Ft.height,gt.depth,0,ee,$t,Ft.data)}else{V&&yt&&e.texStorage2D(n.TEXTURE_2D,Xt,Gt,Dt[0].width,Dt[0].height);for(let z=0,Et=Dt.length;z<Et;z++)Ft=Dt[z],A.format!==xn?ee!==null?V?Nt&&e.compressedTexSubImage2D(n.TEXTURE_2D,z,0,0,Ft.width,Ft.height,ee,Ft.data):e.compressedTexImage2D(n.TEXTURE_2D,z,Gt,Ft.width,Ft.height,0,Ft.data):console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()"):V?Nt&&e.texSubImage2D(n.TEXTURE_2D,z,0,0,Ft.width,Ft.height,ee,$t,Ft.data):e.texImage2D(n.TEXTURE_2D,z,Gt,Ft.width,Ft.height,0,ee,$t,Ft.data)}else if(A.isDataArrayTexture)V?(yt&&e.texStorage3D(n.TEXTURE_2D_ARRAY,Xt,Gt,gt.width,gt.height,gt.depth),Nt&&e.texSubImage3D(n.TEXTURE_2D_ARRAY,0,0,0,0,gt.width,gt.height,gt.depth,ee,$t,gt.data)):e.texImage3D(n.TEXTURE_2D_ARRAY,0,Gt,gt.width,gt.height,gt.depth,0,ee,$t,gt.data);else if(A.isData3DTexture)V?(yt&&e.texStorage3D(n.TEXTURE_3D,Xt,Gt,gt.width,gt.height,gt.depth),Nt&&e.texSubImage3D(n.TEXTURE_3D,0,0,0,0,gt.width,gt.height,gt.depth,ee,$t,gt.data)):e.texImage3D(n.TEXTURE_3D,0,Gt,gt.width,gt.height,gt.depth,0,ee,$t,gt.data);else if(A.isFramebufferTexture){if(yt)if(V)e.texStorage2D(n.TEXTURE_2D,Xt,Gt,gt.width,gt.height);else{let z=gt.width,Et=gt.height;for(let Mt=0;Mt<Xt;Mt++)e.texImage2D(n.TEXTURE_2D,Mt,Gt,z,Et,0,ee,$t,null),z>>=1,Et>>=1}}else if(Dt.length>0&&te){V&&yt&&e.texStorage2D(n.TEXTURE_2D,Xt,Gt,Dt[0].width,Dt[0].height);for(let z=0,Et=Dt.length;z<Et;z++)Ft=Dt[z],V?Nt&&e.texSubImage2D(n.TEXTURE_2D,z,0,0,ee,$t,Ft):e.texImage2D(n.TEXTURE_2D,z,Gt,ee,$t,Ft);A.generateMipmaps=!1}else V?(yt&&e.texStorage2D(n.TEXTURE_2D,Xt,Gt,gt.width,gt.height),Nt&&e.texSubImage2D(n.TEXTURE_2D,0,0,0,ee,$t,gt)):e.texImage2D(n.TEXTURE_2D,0,Gt,ee,$t,gt);L(A,te)&&S(st),Lt.__version=ut.version,A.onUpdate&&A.onUpdate(A)}R.__version=A.version}function mt(R,A,Q){if(A.image.length!==6)return;let st=nt(R,A),at=A.source;e.bindTexture(n.TEXTURE_CUBE_MAP,R.__webglTexture,n.TEXTURE0+Q);let ut=i.get(at);if(at.version!==ut.__version||st===!0){e.activeTexture(n.TEXTURE0+Q);let Lt=me.getPrimaries(me.workingColorSpace),_t=A.colorSpace===un?null:me.getPrimaries(A.colorSpace),Ct=A.colorSpace===un||Lt===_t?n.NONE:n.BROWSER_DEFAULT_WEBGL;n.pixelStorei(n.UNPACK_FLIP_Y_WEBGL,A.flipY),n.pixelStorei(n.UNPACK_PREMULTIPLY_ALPHA_WEBGL,A.premultiplyAlpha),n.pixelStorei(n.UNPACK_ALIGNMENT,A.unpackAlignment),n.pixelStorei(n.UNPACK_COLORSPACE_CONVERSION_WEBGL,Ct);let Vt=A.isCompressedTexture||A.image[0].isCompressedTexture,qt=A.image[0]&&A.image[0].isDataTexture,gt=[];for(let z=0;z<6;z++)!Vt&&!qt?gt[z]=T(A.image[z],!1,!0,r.maxCubemapSize):gt[z]=qt?A.image[z].image:A.image[z],gt[z]=It(A,gt[z]);let te=gt[0],ee=y(te)||l,$t=o.convert(A.format,A.colorSpace),Gt=o.convert(A.type),Ft=I(A.internalFormat,$t,Gt,A.colorSpace),Dt=l&&A.isVideoTexture!==!0,V=ut.__version===void 0||st===!0,yt=at.dataReady,Nt=H(A,te,ee);Tt(n.TEXTURE_CUBE_MAP,A,ee);let Xt;if(Vt){Dt&&V&&e.texStorage2D(n.TEXTURE_CUBE_MAP,Nt,Ft,te.width,te.height);for(let z=0;z<6;z++){Xt=gt[z].mipmaps;for(let Et=0;Et<Xt.length;Et++){let Mt=Xt[Et];A.format!==xn?$t!==null?Dt?yt&&e.compressedTexSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et,0,0,Mt.width,Mt.height,$t,Mt.data):e.compressedTexImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et,Ft,Mt.width,Mt.height,0,Mt.data):console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()"):Dt?yt&&e.texSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et,0,0,Mt.width,Mt.height,$t,Gt,Mt.data):e.texImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et,Ft,Mt.width,Mt.height,0,$t,Gt,Mt.data)}}}else{Xt=A.mipmaps,Dt&&V&&(Xt.length>0&&Nt++,e.texStorage2D(n.TEXTURE_CUBE_MAP,Nt,Ft,gt[0].width,gt[0].height));for(let z=0;z<6;z++)if(qt){Dt?yt&&e.texSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,0,0,0,gt[z].width,gt[z].height,$t,Gt,gt[z].data):e.texImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,0,Ft,gt[z].width,gt[z].height,0,$t,Gt,gt[z].data);for(let Et=0;Et<Xt.length;Et++){let Ht=Xt[Et].image[z].image;Dt?yt&&e.texSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et+1,0,0,Ht.width,Ht.height,$t,Gt,Ht.data):e.texImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et+1,Ft,Ht.width,Ht.height,0,$t,Gt,Ht.data)}}else{Dt?yt&&e.texSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,0,0,0,$t,Gt,gt[z]):e.texImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,0,Ft,$t,Gt,gt[z]);for(let Et=0;Et<Xt.length;Et++){let Mt=Xt[Et];Dt?yt&&e.texSubImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et+1,0,0,$t,Gt,Mt.image[z]):e.texImage2D(n.TEXTURE_CUBE_MAP_POSITIVE_X+z,Et+1,Ft,$t,Gt,Mt.image[z])}}}L(A,ee)&&S(n.TEXTURE_CUBE_MAP),ut.__version=at.version,A.onUpdate&&A.onUpdate(A)}R.__version=A.version}function At(R,A,Q,st,at,ut){let Lt=o.convert(Q.format,Q.colorSpace),_t=o.convert(Q.type),Ct=I(Q.internalFormat,Lt,_t,Q.colorSpace);if(!i.get(A).__hasExternalTextures){let qt=Math.max(1,A.width>>ut),gt=Math.max(1,A.height>>ut);at===n.TEXTURE_3D||at===n.TEXTURE_2D_ARRAY?e.texImage3D(at,ut,Ct,qt,gt,A.depth,0,Lt,_t,null):e.texImage2D(at,ut,Ct,qt,gt,0,Lt,_t,null)}e.bindFramebuffer(n.FRAMEBUFFER,R),ht(A)?u.framebufferTexture2DMultisampleEXT(n.FRAMEBUFFER,st,at,i.get(Q).__webglTexture,0,vt(A)):(at===n.TEXTURE_2D||at>=n.TEXTURE_CUBE_MAP_POSITIVE_X&&at<=n.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&n.framebufferTexture2D(n.FRAMEBUFFER,st,at,i.get(Q).__webglTexture,ut),e.bindFramebuffer(n.FRAMEBUFFER,null)}function Pt(R,A,Q){if(n.bindRenderbuffer(n.RENDERBUFFER,R),A.depthBuffer&&!A.stencilBuffer){let st=l===!0?n.DEPTH_COMPONENT24:n.DEPTH_COMPONENT16;if(Q||ht(A)){let at=A.depthTexture;at&&at.isDepthTexture&&(at.type===kn?st=n.DEPTH_COMPONENT32F:at.type===$n&&(st=n.DEPTH_COMPONENT24));let ut=vt(A);ht(A)?u.renderbufferStorageMultisampleEXT(n.RENDERBUFFER,ut,st,A.width,A.height):n.renderbufferStorageMultisample(n.RENDERBUFFER,ut,st,A.width,A.height)}else n.renderbufferStorage(n.RENDERBUFFER,st,A.width,A.height);n.framebufferRenderbuffer(n.FRAMEBUFFER,n.DEPTH_ATTACHMENT,n.RENDERBUFFER,R)}else if(A.depthBuffer&&A.stencilBuffer){let st=vt(A);Q&&ht(A)===!1?n.renderbufferStorageMultisample(n.RENDERBUFFER,st,n.DEPTH24_STENCIL8,A.width,A.height):ht(A)?u.renderbufferStorageMultisampleEXT(n.RENDERBUFFER,st,n.DEPTH24_STENCIL8,A.width,A.height):n.renderbufferStorage(n.RENDERBUFFER,n.DEPTH_STENCIL,A.width,A.height),n.framebufferRenderbuffer(n.FRAMEBUFFER,n.DEPTH_STENCIL_ATTACHMENT,n.RENDERBUFFER,R)}else{let st=A.isWebGLMultipleRenderTargets===!0?A.texture:[A.texture];for(let at=0;at<st.length;at++){let ut=st[at],Lt=o.convert(ut.format,ut.colorSpace),_t=o.convert(ut.type),Ct=I(ut.internalFormat,Lt,_t,ut.colorSpace),Vt=vt(A);Q&&ht(A)===!1?n.renderbufferStorageMultisample(n.RENDERBUFFER,Vt,Ct,A.width,A.height):ht(A)?u.renderbufferStorageMultisampleEXT(n.RENDERBUFFER,Vt,Ct,A.width,A.height):n.renderbufferStorage(n.RENDERBUFFER,Ct,A.width,A.height)}}n.bindRenderbuffer(n.RENDERBUFFER,null)}function wt(R,A){if(A&&A.isWebGLCubeRenderTarget)throw new Error("Depth Texture with cube render targets is not supported");if(e.bindFramebuffer(n.FRAMEBUFFER,R),!(A.depthTexture&&A.depthTexture.isDepthTexture))throw new Error("renderTarget.depthTexture must be an instance of THREE.DepthTexture");(!i.get(A.depthTexture).__webglTexture||A.depthTexture.image.width!==A.width||A.depthTexture.image.height!==A.height)&&(A.depthTexture.image.width=A.width,A.depthTexture.image.height=A.height,A.depthTexture.needsUpdate=!0),q(A.depthTexture,0);let st=i.get(A.depthTexture).__webglTexture,at=vt(A);if(A.depthTexture.format===yi)ht(A)?u.framebufferTexture2DMultisampleEXT(n.FRAMEBUFFER,n.DEPTH_ATTACHMENT,n.TEXTURE_2D,st,0,at):n.framebufferTexture2D(n.FRAMEBUFFER,n.DEPTH_ATTACHMENT,n.TEXTURE_2D,st,0);else if(A.depthTexture.format===ls)ht(A)?u.framebufferTexture2DMultisampleEXT(n.FRAMEBUFFER,n.DEPTH_STENCIL_ATTACHMENT,n.TEXTURE_2D,st,0,at):n.framebufferTexture2D(n.FRAMEBUFFER,n.DEPTH_STENCIL_ATTACHMENT,n.TEXTURE_2D,st,0);else throw new Error("Unknown depthTexture format")}function kt(R){let A=i.get(R),Q=R.isWebGLCubeRenderTarget===!0;if(R.depthTexture&&!A.__autoAllocateDepthBuffer){if(Q)throw new Error("target.depthTexture not supported in Cube render targets");wt(A.__webglFramebuffer,R)}else if(Q){A.__webglDepthbuffer=[];for(let st=0;st<6;st++)e.bindFramebuffer(n.FRAMEBUFFER,A.__webglFramebuffer[st]),A.__webglDepthbuffer[st]=n.createRenderbuffer(),Pt(A.__webglDepthbuffer[st],R,!1)}else e.bindFramebuffer(n.FRAMEBUFFER,A.__webglFramebuffer),A.__webglDepthbuffer=n.createRenderbuffer(),Pt(A.__webglDepthbuffer,R,!1);e.bindFramebuffer(n.FRAMEBUFFER,null)}function Ut(R,A,Q){let st=i.get(R);A!==void 0&&At(st.__webglFramebuffer,R,R.texture,n.COLOR_ATTACHMENT0,n.TEXTURE_2D,0),Q!==void 0&&kt(R)}function k(R){let A=R.texture,Q=i.get(R),st=i.get(A);R.addEventListener("dispose",et),R.isWebGLMultipleRenderTargets!==!0&&(st.__webglTexture===void 0&&(st.__webglTexture=n.createTexture()),st.__version=A.version,c.memory.textures++);let at=R.isWebGLCubeRenderTarget===!0,ut=R.isWebGLMultipleRenderTargets===!0,Lt=y(R)||l;if(at){Q.__webglFramebuffer=[];for(let _t=0;_t<6;_t++)if(l&&A.mipmaps&&A.mipmaps.length>0){Q.__webglFramebuffer[_t]=[];for(let Ct=0;Ct<A.mipmaps.length;Ct++)Q.__webglFramebuffer[_t][Ct]=n.createFramebuffer()}else Q.__webglFramebuffer[_t]=n.createFramebuffer()}else{if(l&&A.mipmaps&&A.mipmaps.length>0){Q.__webglFramebuffer=[];for(let _t=0;_t<A.mipmaps.length;_t++)Q.__webglFramebuffer[_t]=n.createFramebuffer()}else Q.__webglFramebuffer=n.createFramebuffer();if(ut)if(r.drawBuffers){let _t=R.texture;for(let Ct=0,Vt=_t.length;Ct<Vt;Ct++){let qt=i.get(_t[Ct]);qt.__webglTexture===void 0&&(qt.__webglTexture=n.createTexture(),c.memory.textures++)}}else console.warn("THREE.WebGLRenderer: WebGLMultipleRenderTargets can only be used with WebGL2 or WEBGL_draw_buffers extension.");if(l&&R.samples>0&&ht(R)===!1){let _t=ut?A:[A];Q.__webglMultisampledFramebuffer=n.createFramebuffer(),Q.__webglColorRenderbuffer=[],e.bindFramebuffer(n.FRAMEBUFFER,Q.__webglMultisampledFramebuffer);for(let Ct=0;Ct<_t.length;Ct++){let Vt=_t[Ct];Q.__webglColorRenderbuffer[Ct]=n.createRenderbuffer(),n.bindRenderbuffer(n.RENDERBUFFER,Q.__webglColorRenderbuffer[Ct]);let qt=o.convert(Vt.format,Vt.colorSpace),gt=o.convert(Vt.type),te=I(Vt.internalFormat,qt,gt,Vt.colorSpace,R.isXRRenderTarget===!0),ee=vt(R);n.renderbufferStorageMultisample(n.RENDERBUFFER,ee,te,R.width,R.height),n.framebufferRenderbuffer(n.FRAMEBUFFER,n.COLOR_ATTACHMENT0+Ct,n.RENDERBUFFER,Q.__webglColorRenderbuffer[Ct])}n.bindRenderbuffer(n.RENDERBUFFER,null),R.depthBuffer&&(Q.__webglDepthRenderbuffer=n.createRenderbuffer(),Pt(Q.__webglDepthRenderbuffer,R,!0)),e.bindFramebuffer(n.FRAMEBUFFER,null)}}if(at){e.bindTexture(n.TEXTURE_CUBE_MAP,st.__webglTexture),Tt(n.TEXTURE_CUBE_MAP,A,Lt);for(let _t=0;_t<6;_t++)if(l&&A.mipmaps&&A.mipmaps.length>0)for(let Ct=0;Ct<A.mipmaps.length;Ct++)At(Q.__webglFramebuffer[_t][Ct],R,A,n.COLOR_ATTACHMENT0,n.TEXTURE_CUBE_MAP_POSITIVE_X+_t,Ct);else At(Q.__webglFramebuffer[_t],R,A,n.COLOR_ATTACHMENT0,n.TEXTURE_CUBE_MAP_POSITIVE_X+_t,0);L(A,Lt)&&S(n.TEXTURE_CUBE_MAP),e.unbindTexture()}else if(ut){let _t=R.texture;for(let Ct=0,Vt=_t.length;Ct<Vt;Ct++){let qt=_t[Ct],gt=i.get(qt);e.bindTexture(n.TEXTURE_2D,gt.__webglTexture),Tt(n.TEXTURE_2D,qt,Lt),At(Q.__webglFramebuffer,R,qt,n.COLOR_ATTACHMENT0+Ct,n.TEXTURE_2D,0),L(qt,Lt)&&S(n.TEXTURE_2D)}e.unbindTexture()}else{let _t=n.TEXTURE_2D;if((R.isWebGL3DRenderTarget||R.isWebGLArrayRenderTarget)&&(l?_t=R.isWebGL3DRenderTarget?n.TEXTURE_3D:n.TEXTURE_2D_ARRAY:console.error("THREE.WebGLTextures: THREE.Data3DTexture and THREE.DataArrayTexture only supported with WebGL2.")),e.bindTexture(_t,st.__webglTexture),Tt(_t,A,Lt),l&&A.mipmaps&&A.mipmaps.length>0)for(let Ct=0;Ct<A.mipmaps.length;Ct++)At(Q.__webglFramebuffer[Ct],R,A,n.COLOR_ATTACHMENT0,_t,Ct);else At(Q.__webglFramebuffer,R,A,n.COLOR_ATTACHMENT0,_t,0);L(A,Lt)&&S(_t),e.unbindTexture()}R.depthBuffer&&kt(R)}function St(R){let A=y(R)||l,Q=R.isWebGLMultipleRenderTargets===!0?R.texture:[R.texture];for(let st=0,at=Q.length;st<at;st++){let ut=Q[st];if(L(ut,A)){let Lt=R.isWebGLCubeRenderTarget?n.TEXTURE_CUBE_MAP:n.TEXTURE_2D,_t=i.get(ut).__webglTexture;e.bindTexture(Lt,_t),S(Lt),e.unbindTexture()}}}function ct(R){if(l&&R.samples>0&&ht(R)===!1){let A=R.isWebGLMultipleRenderTargets?R.texture:[R.texture],Q=R.width,st=R.height,at=n.COLOR_BUFFER_BIT,ut=[],Lt=R.stencilBuffer?n.DEPTH_STENCIL_ATTACHMENT:n.DEPTH_ATTACHMENT,_t=i.get(R),Ct=R.isWebGLMultipleRenderTargets===!0;if(Ct)for(let Vt=0;Vt<A.length;Vt++)e.bindFramebuffer(n.FRAMEBUFFER,_t.__webglMultisampledFramebuffer),n.framebufferRenderbuffer(n.FRAMEBUFFER,n.COLOR_ATTACHMENT0+Vt,n.RENDERBUFFER,null),e.bindFramebuffer(n.FRAMEBUFFER,_t.__webglFramebuffer),n.framebufferTexture2D(n.DRAW_FRAMEBUFFER,n.COLOR_ATTACHMENT0+Vt,n.TEXTURE_2D,null,0);e.bindFramebuffer(n.READ_FRAMEBUFFER,_t.__webglMultisampledFramebuffer),e.bindFramebuffer(n.DRAW_FRAMEBUFFER,_t.__webglFramebuffer);for(let Vt=0;Vt<A.length;Vt++){ut.push(n.COLOR_ATTACHMENT0+Vt),R.depthBuffer&&ut.push(Lt);let qt=_t.__ignoreDepthValues!==void 0?_t.__ignoreDepthValues:!1;if(qt===!1&&(R.depthBuffer&&(at|=n.DEPTH_BUFFER_BIT),R.stencilBuffer&&(at|=n.STENCIL_BUFFER_BIT)),Ct&&n.framebufferRenderbuffer(n.READ_FRAMEBUFFER,n.COLOR_ATTACHMENT0,n.RENDERBUFFER,_t.__webglColorRenderbuffer[Vt]),qt===!0&&(n.invalidateFramebuffer(n.READ_FRAMEBUFFER,[Lt]),n.invalidateFramebuffer(n.DRAW_FRAMEBUFFER,[Lt])),Ct){let gt=i.get(A[Vt]).__webglTexture;n.framebufferTexture2D(n.DRAW_FRAMEBUFFER,n.COLOR_ATTACHMENT0,n.TEXTURE_2D,gt,0)}n.blitFramebuffer(0,0,Q,st,0,0,Q,st,at,n.NEAREST),f&&n.invalidateFramebuffer(n.READ_FRAMEBUFFER,ut)}if(e.bindFramebuffer(n.READ_FRAMEBUFFER,null),e.bindFramebuffer(n.DRAW_FRAMEBUFFER,null),Ct)for(let Vt=0;Vt<A.length;Vt++){e.bindFramebuffer(n.FRAMEBUFFER,_t.__webglMultisampledFramebuffer),n.framebufferRenderbuffer(n.FRAMEBUFFER,n.COLOR_ATTACHMENT0+Vt,n.RENDERBUFFER,_t.__webglColorRenderbuffer[Vt]);let qt=i.get(A[Vt]).__webglTexture;e.bindFramebuffer(n.FRAMEBUFFER,_t.__webglFramebuffer),n.framebufferTexture2D(n.DRAW_FRAMEBUFFER,n.COLOR_ATTACHMENT0+Vt,n.TEXTURE_2D,qt,0)}e.bindFramebuffer(n.DRAW_FRAMEBUFFER,_t.__webglMultisampledFramebuffer)}}function vt(R){return Math.min(r.maxSamples,R.samples)}function ht(R){let A=i.get(R);return l&&R.samples>0&&t.has("WEBGL_multisampled_render_to_texture")===!0&&A.__useRenderToTexture!==!1}function zt(R){let A=c.render.frame;p.get(R)!==A&&(p.set(R,A),R.update())}function It(R,A){let Q=R.colorSpace,st=R.format,at=R.type;return R.isCompressedTexture===!0||R.isVideoTexture===!0||R.format===pa||Q!==Hn&&Q!==un&&(me.getTransfer(Q)===xe?l===!1?t.has("EXT_sRGB")===!0&&st===xn?(R.format=pa,R.minFilter=en,R.generateMipmaps=!1):A=Hr.sRGBToLinear(A):(st!==xn||at!==ti)&&console.warn("THREE.WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType."):console.error("THREE.WebGLTextures: Unsupported texture color space:",Q)),A}this.allocateTextureUnit=U,this.resetTextureUnits=j,this.setTexture2D=q,this.setTexture2DArray=N,this.setTexture3D=P,this.setTextureCube=W,this.rebindTextures=Ut,this.setupRenderTarget=k,this.updateRenderTargetMipmap=St,this.updateMultisampleRenderTarget=ct,this.setupDepthRenderbuffer=kt,this.setupFrameBufferTexture=At,this.useMultisampledRTT=ht}function m0(n,t,e){let i=e.isWebGL2;function r(o,c=un){let l,u=me.getTransfer(c);if(o===ti)return n.UNSIGNED_BYTE;if(o===oh)return n.UNSIGNED_SHORT_4_4_4_4;if(o===ah)return n.UNSIGNED_SHORT_5_5_5_1;if(o===Zu)return n.BYTE;if(o===Ju)return n.SHORT;if(o===tl)return n.UNSIGNED_SHORT;if(o===rh)return n.INT;if(o===$n)return n.UNSIGNED_INT;if(o===kn)return n.FLOAT;if(o===Os)return i?n.HALF_FLOAT:(l=t.get("OES_texture_half_float"),l!==null?l.HALF_FLOAT_OES:null);if(o===Ku)return n.ALPHA;if(o===xn)return n.RGBA;if(o===$u)return n.LUMINANCE;if(o===ju)return n.LUMINANCE_ALPHA;if(o===yi)return n.DEPTH_COMPONENT;if(o===ls)return n.DEPTH_STENCIL;if(o===pa)return l=t.get("EXT_sRGB"),l!==null?l.SRGB_ALPHA_EXT:null;if(o===Qu)return n.RED;if(o===lh)return n.RED_INTEGER;if(o===tf)return n.RG;if(o===ch)return n.RG_INTEGER;if(o===hh)return n.RGBA_INTEGER;if(o===Po||o===Co||o===Io||o===Ro)if(u===xe)if(l=t.get("WEBGL_compressed_texture_s3tc_srgb"),l!==null){if(o===Po)return l.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(o===Co)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(o===Io)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(o===Ro)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(l=t.get("WEBGL_compressed_texture_s3tc"),l!==null){if(o===Po)return l.COMPRESSED_RGB_S3TC_DXT1_EXT;if(o===Co)return l.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(o===Io)return l.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(o===Ro)return l.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(o===Al||o===Pl||o===Cl||o===Il)if(l=t.get("WEBGL_compressed_texture_pvrtc"),l!==null){if(o===Al)return l.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(o===Pl)return l.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(o===Cl)return l.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(o===Il)return l.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(o===uh)return l=t.get("WEBGL_compressed_texture_etc1"),l!==null?l.COMPRESSED_RGB_ETC1_WEBGL:null;if(o===Rl||o===Ll)if(l=t.get("WEBGL_compressed_texture_etc"),l!==null){if(o===Rl)return u===xe?l.COMPRESSED_SRGB8_ETC2:l.COMPRESSED_RGB8_ETC2;if(o===Ll)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:l.COMPRESSED_RGBA8_ETC2_EAC}else return null;if(o===Dl||o===Nl||o===Ol||o===Ul||o===Fl||o===Bl||o===zl||o===kl||o===Vl||o===Hl||o===Gl||o===Xl||o===Wl||o===Yl)if(l=t.get("WEBGL_compressed_texture_astc"),l!==null){if(o===Dl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:l.COMPRESSED_RGBA_ASTC_4x4_KHR;if(o===Nl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:l.COMPRESSED_RGBA_ASTC_5x4_KHR;if(o===Ol)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:l.COMPRESSED_RGBA_ASTC_5x5_KHR;if(o===Ul)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:l.COMPRESSED_RGBA_ASTC_6x5_KHR;if(o===Fl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:l.COMPRESSED_RGBA_ASTC_6x6_KHR;if(o===Bl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:l.COMPRESSED_RGBA_ASTC_8x5_KHR;if(o===zl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:l.COMPRESSED_RGBA_ASTC_8x6_KHR;if(o===kl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:l.COMPRESSED_RGBA_ASTC_8x8_KHR;if(o===Vl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:l.COMPRESSED_RGBA_ASTC_10x5_KHR;if(o===Hl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:l.COMPRESSED_RGBA_ASTC_10x6_KHR;if(o===Gl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:l.COMPRESSED_RGBA_ASTC_10x8_KHR;if(o===Xl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:l.COMPRESSED_RGBA_ASTC_10x10_KHR;if(o===Wl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:l.COMPRESSED_RGBA_ASTC_12x10_KHR;if(o===Yl)return u===xe?l.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:l.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(o===Lo||o===ql||o===Zl)if(l=t.get("EXT_texture_compression_bptc"),l!==null){if(o===Lo)return u===xe?l.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:l.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(o===ql)return l.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(o===Zl)return l.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(o===ef||o===Jl||o===Kl||o===$l)if(l=t.get("EXT_texture_compression_rgtc"),l!==null){if(o===Lo)return l.COMPRESSED_RED_RGTC1_EXT;if(o===Jl)return l.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(o===Kl)return l.COMPRESSED_RED_GREEN_RGTC2_EXT;if(o===$l)return l.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return o===_i?i?n.UNSIGNED_INT_24_8:(l=t.get("WEBGL_depth_texture"),l!==null?l.UNSIGNED_INT_24_8_WEBGL:null):n[o]!==void 0?n[o]:null}return{convert:r}}var Pa=class extends $e{constructor(t=[]){super(),this.isArrayCamera=!0,this.cameras=t}},vn=class extends Ye{constructor(){super(),this.isGroup=!0,this.type="Group"}},g0={type:"move"},Rs=class{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new vn,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new vn,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new Y,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new Y),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new vn,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new Y,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new Y),this._grip}dispatchEvent(t){return this._targetRay!==null&&this._targetRay.dispatchEvent(t),this._grip!==null&&this._grip.dispatchEvent(t),this._hand!==null&&this._hand.dispatchEvent(t),this}connect(t){if(t&&t.hand){let e=this._hand;if(e)for(let i of t.hand.values())this._getHandJoint(e,i)}return this.dispatchEvent({type:"connected",data:t}),this}disconnect(t){return this.dispatchEvent({type:"disconnected",data:t}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(t,e,i){let r=null,o=null,c=null,l=this._targetRay,u=this._grip,f=this._hand;if(t&&e.session.visibilityState!=="visible-blurred"){if(f&&t.hand){c=!0;for(let T of t.hand.values()){let y=e.getJointPose(T,i),x=this._getHandJoint(f,T);y!==null&&(x.matrix.fromArray(y.transform.matrix),x.matrix.decompose(x.position,x.rotation,x.scale),x.matrixWorldNeedsUpdate=!0,x.jointRadius=y.radius),x.visible=y!==null}let p=f.joints["index-finger-tip"],m=f.joints["thumb-tip"],_=p.position.distanceTo(m.position),v=.02,M=.005;f.inputState.pinching&&_>v+M?(f.inputState.pinching=!1,this.dispatchEvent({type:"pinchend",handedness:t.handedness,target:this})):!f.inputState.pinching&&_<=v-M&&(f.inputState.pinching=!0,this.dispatchEvent({type:"pinchstart",handedness:t.handedness,target:this}))}else u!==null&&t.gripSpace&&(o=e.getPose(t.gripSpace,i),o!==null&&(u.matrix.fromArray(o.transform.matrix),u.matrix.decompose(u.position,u.rotation,u.scale),u.matrixWorldNeedsUpdate=!0,o.linearVelocity?(u.hasLinearVelocity=!0,u.linearVelocity.copy(o.linearVelocity)):u.hasLinearVelocity=!1,o.angularVelocity?(u.hasAngularVelocity=!0,u.angularVelocity.copy(o.angularVelocity)):u.hasAngularVelocity=!1));l!==null&&(r=e.getPose(t.targetRaySpace,i),r===null&&o!==null&&(r=o),r!==null&&(l.matrix.fromArray(r.transform.matrix),l.matrix.decompose(l.position,l.rotation,l.scale),l.matrixWorldNeedsUpdate=!0,r.linearVelocity?(l.hasLinearVelocity=!0,l.linearVelocity.copy(r.linearVelocity)):l.hasLinearVelocity=!1,r.angularVelocity?(l.hasAngularVelocity=!0,l.angularVelocity.copy(r.angularVelocity)):l.hasAngularVelocity=!1,this.dispatchEvent(g0)))}return l!==null&&(l.visible=r!==null),u!==null&&(u.visible=o!==null),f!==null&&(f.visible=c!==null),this}_getHandJoint(t,e){if(t.joints[e.jointName]===void 0){let i=new vn;i.matrixAutoUpdate=!1,i.visible=!1,t.joints[e.jointName]=i,t.add(i)}return t.joints[e.jointName]}},_0=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,y0=`
uniform sampler2DArray depthColor;
uniform float depthWidth;
uniform float depthHeight;

void main() {

	vec2 coord = vec2( gl_FragCoord.x / depthWidth, gl_FragCoord.y / depthHeight );

	if ( coord.x >= 1.0 ) {

		gl_FragDepthEXT = texture( depthColor, vec3( coord.x - 1.0, coord.y, 1 ) ).r;

	} else {

		gl_FragDepthEXT = texture( depthColor, vec3( coord.x, coord.y, 0 ) ).r;

	}

}`,Ca=class{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(t,e,i){if(this.texture===null){let r=new fn,o=t.properties.get(r);o.__webglTexture=e.texture,(e.depthNear!=i.depthNear||e.depthFar!=i.depthFar)&&(this.depthNear=e.depthNear,this.depthFar=e.depthFar),this.texture=r}}render(t,e){if(this.texture!==null){if(this.mesh===null){let i=e.cameras[0].viewport,r=new An({extensions:{fragDepth:!0},vertexShader:_0,fragmentShader:y0,uniforms:{depthColor:{value:this.texture},depthWidth:{value:i.z},depthHeight:{value:i.w}}});this.mesh=new Ae(new Jr(20,20),r)}t.render(this.mesh,e)}}reset(){this.texture=null,this.mesh=null}},Ia=class extends wn{constructor(t,e){super();let i=this,r=null,o=1,c=null,l="local-floor",u=1,f=null,p=null,m=null,_=null,v=null,M=null,T=new Ca,y=e.getContextAttributes(),x=null,L=null,S=[],I=[],H=new bt,F=null,B=new $e;B.layers.enable(1),B.viewport=new ke;let et=new $e;et.layers.enable(2),et.viewport=new ke;let ft=[B,et],E=new Pa;E.layers.enable(1),E.layers.enable(2);let w=null,J=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(nt){let dt=S[nt];return dt===void 0&&(dt=new Rs,S[nt]=dt),dt.getTargetRaySpace()},this.getControllerGrip=function(nt){let dt=S[nt];return dt===void 0&&(dt=new Rs,S[nt]=dt),dt.getGripSpace()},this.getHand=function(nt){let dt=S[nt];return dt===void 0&&(dt=new Rs,S[nt]=dt),dt.getHandSpace()};function j(nt){let dt=I.indexOf(nt.inputSource);if(dt===-1)return;let mt=S[dt];mt!==void 0&&(mt.update(nt.inputSource,nt.frame,f||c),mt.dispatchEvent({type:nt.type,data:nt.inputSource}))}function U(){r.removeEventListener("select",j),r.removeEventListener("selectstart",j),r.removeEventListener("selectend",j),r.removeEventListener("squeeze",j),r.removeEventListener("squeezestart",j),r.removeEventListener("squeezeend",j),r.removeEventListener("end",U),r.removeEventListener("inputsourceschange",O);for(let nt=0;nt<S.length;nt++){let dt=I[nt];dt!==null&&(I[nt]=null,S[nt].disconnect(dt))}w=null,J=null,T.reset(),t.setRenderTarget(x),v=null,_=null,m=null,r=null,L=null,Tt.stop(),i.isPresenting=!1,t.setPixelRatio(F),t.setSize(H.width,H.height,!1),i.dispatchEvent({type:"sessionend"})}this.setFramebufferScaleFactor=function(nt){o=nt,i.isPresenting===!0&&console.warn("THREE.WebXRManager: Cannot change framebuffer scale while presenting.")},this.setReferenceSpaceType=function(nt){l=nt,i.isPresenting===!0&&console.warn("THREE.WebXRManager: Cannot change reference space type while presenting.")},this.getReferenceSpace=function(){return f||c},this.setReferenceSpace=function(nt){f=nt},this.getBaseLayer=function(){return _!==null?_:v},this.getBinding=function(){return m},this.getFrame=function(){return M},this.getSession=function(){return r},this.setSession=async function(nt){if(r=nt,r!==null){if(x=t.getRenderTarget(),r.addEventListener("select",j),r.addEventListener("selectstart",j),r.addEventListener("selectend",j),r.addEventListener("squeeze",j),r.addEventListener("squeezestart",j),r.addEventListener("squeezeend",j),r.addEventListener("end",U),r.addEventListener("inputsourceschange",O),y.xrCompatible!==!0&&await e.makeXRCompatible(),F=t.getPixelRatio(),t.getSize(H),r.renderState.layers===void 0||t.capabilities.isWebGL2===!1){let dt={antialias:r.renderState.layers===void 0?y.antialias:!0,alpha:!0,depth:y.depth,stencil:y.stencil,framebufferScaleFactor:o};v=new XRWebGLLayer(r,e,dt),r.updateRenderState({baseLayer:v}),t.setPixelRatio(1),t.setSize(v.framebufferWidth,v.framebufferHeight,!1),L=new Gn(v.framebufferWidth,v.framebufferHeight,{format:xn,type:ti,colorSpace:t.outputColorSpace,stencilBuffer:y.stencil})}else{let dt=null,mt=null,At=null;y.depth&&(At=y.stencil?e.DEPTH24_STENCIL8:e.DEPTH_COMPONENT24,dt=y.stencil?ls:yi,mt=y.stencil?_i:$n);let Pt={colorFormat:e.RGBA8,depthFormat:At,scaleFactor:o};m=new XRWebGLBinding(r,e),_=m.createProjectionLayer(Pt),r.updateRenderState({layers:[_]}),t.setPixelRatio(1),t.setSize(_.textureWidth,_.textureHeight,!1),L=new Gn(_.textureWidth,_.textureHeight,{format:xn,type:ti,depthTexture:new jr(_.textureWidth,_.textureHeight,mt,void 0,void 0,void 0,void 0,void 0,void 0,dt),stencilBuffer:y.stencil,colorSpace:t.outputColorSpace,samples:y.antialias?4:0});let wt=t.properties.get(L);wt.__ignoreDepthValues=_.ignoreDepthValues}L.isXRRenderTarget=!0,this.setFoveation(u),f=null,c=await r.requestReferenceSpace(l),Tt.setContext(r),Tt.start(),i.isPresenting=!0,i.dispatchEvent({type:"sessionstart"})}},this.getEnvironmentBlendMode=function(){if(r!==null)return r.environmentBlendMode};function O(nt){for(let dt=0;dt<nt.removed.length;dt++){let mt=nt.removed[dt],At=I.indexOf(mt);At>=0&&(I[At]=null,S[At].disconnect(mt))}for(let dt=0;dt<nt.added.length;dt++){let mt=nt.added[dt],At=I.indexOf(mt);if(At===-1){for(let wt=0;wt<S.length;wt++)if(wt>=I.length){I.push(mt),At=wt;break}else if(I[wt]===null){I[wt]=mt,At=wt;break}if(At===-1)break}let Pt=S[At];Pt&&Pt.connect(mt)}}let q=new Y,N=new Y;function P(nt,dt,mt){q.setFromMatrixPosition(dt.matrixWorld),N.setFromMatrixPosition(mt.matrixWorld);let At=q.distanceTo(N),Pt=dt.projectionMatrix.elements,wt=mt.projectionMatrix.elements,kt=Pt[14]/(Pt[10]-1),Ut=Pt[14]/(Pt[10]+1),k=(Pt[9]+1)/Pt[5],St=(Pt[9]-1)/Pt[5],ct=(Pt[8]-1)/Pt[0],vt=(wt[8]+1)/wt[0],ht=kt*ct,zt=kt*vt,It=At/(-ct+vt),R=It*-ct;dt.matrixWorld.decompose(nt.position,nt.quaternion,nt.scale),nt.translateX(R),nt.translateZ(It),nt.matrixWorld.compose(nt.position,nt.quaternion,nt.scale),nt.matrixWorldInverse.copy(nt.matrixWorld).invert();let A=kt+It,Q=Ut+It,st=ht-R,at=zt+(At-R),ut=k*Ut/Q*A,Lt=St*Ut/Q*A;nt.projectionMatrix.makePerspective(st,at,ut,Lt,A,Q),nt.projectionMatrixInverse.copy(nt.projectionMatrix).invert()}function W(nt,dt){dt===null?nt.matrixWorld.copy(nt.matrix):nt.matrixWorld.multiplyMatrices(dt.matrixWorld,nt.matrix),nt.matrixWorldInverse.copy(nt.matrixWorld).invert()}this.updateCamera=function(nt){if(r===null)return;T.texture!==null&&(nt.near=T.depthNear,nt.far=T.depthFar),E.near=et.near=B.near=nt.near,E.far=et.far=B.far=nt.far,(w!==E.near||J!==E.far)&&(r.updateRenderState({depthNear:E.near,depthFar:E.far}),w=E.near,J=E.far,B.near=w,B.far=J,et.near=w,et.far=J,B.updateProjectionMatrix(),et.updateProjectionMatrix(),nt.updateProjectionMatrix());let dt=nt.parent,mt=E.cameras;W(E,dt);for(let At=0;At<mt.length;At++)W(mt[At],dt);mt.length===2?P(E,B,et):E.projectionMatrix.copy(B.projectionMatrix),Z(nt,E,dt)};function Z(nt,dt,mt){mt===null?nt.matrix.copy(dt.matrixWorld):(nt.matrix.copy(mt.matrixWorld),nt.matrix.invert(),nt.matrix.multiply(dt.matrixWorld)),nt.matrix.decompose(nt.position,nt.quaternion,nt.scale),nt.updateMatrixWorld(!0),nt.projectionMatrix.copy(dt.projectionMatrix),nt.projectionMatrixInverse.copy(dt.projectionMatrixInverse),nt.isPerspectiveCamera&&(nt.fov=Us*2*Math.atan(1/nt.projectionMatrix.elements[5]),nt.zoom=1)}this.getCamera=function(){return E},this.getFoveation=function(){if(!(_===null&&v===null))return u},this.setFoveation=function(nt){u=nt,_!==null&&(_.fixedFoveation=nt),v!==null&&v.fixedFoveation!==void 0&&(v.fixedFoveation=nt)},this.hasDepthSensing=function(){return T.texture!==null};let K=null;function $(nt,dt){if(p=dt.getViewerPose(f||c),M=dt,p!==null){let mt=p.views;v!==null&&(t.setRenderTargetFramebuffer(L,v.framebuffer),t.setRenderTarget(L));let At=!1;mt.length!==E.cameras.length&&(E.cameras.length=0,At=!0);for(let wt=0;wt<mt.length;wt++){let kt=mt[wt],Ut=null;if(v!==null)Ut=v.getViewport(kt);else{let St=m.getViewSubImage(_,kt);Ut=St.viewport,wt===0&&(t.setRenderTargetTextures(L,St.colorTexture,_.ignoreDepthValues?void 0:St.depthStencilTexture),t.setRenderTarget(L))}let k=ft[wt];k===void 0&&(k=new $e,k.layers.enable(wt),k.viewport=new ke,ft[wt]=k),k.matrix.fromArray(kt.transform.matrix),k.matrix.decompose(k.position,k.quaternion,k.scale),k.projectionMatrix.fromArray(kt.projectionMatrix),k.projectionMatrixInverse.copy(k.projectionMatrix).invert(),k.viewport.set(Ut.x,Ut.y,Ut.width,Ut.height),wt===0&&(E.matrix.copy(k.matrix),E.matrix.decompose(E.position,E.quaternion,E.scale)),At===!0&&E.cameras.push(k)}let Pt=r.enabledFeatures;if(Pt&&Pt.includes("depth-sensing")){let wt=m.getDepthInformation(mt[0]);wt&&wt.isValid&&wt.texture&&T.init(t,wt,r.renderState)}}for(let mt=0;mt<S.length;mt++){let At=I[mt],Pt=S[mt];At!==null&&Pt!==void 0&&Pt.update(At,dt,f||c)}T.render(t,E),K&&K(nt,dt),dt.detectedPlanes&&i.dispatchEvent({type:"planesdetected",data:dt}),M=null}let Tt=new vh;Tt.setAnimationLoop($),this.setAnimationLoop=function(nt){K=nt},this.dispose=function(){}}};function x0(n,t){function e(y,x){y.matrixAutoUpdate===!0&&y.updateMatrix(),x.value.copy(y.matrix)}function i(y,x){x.color.getRGB(y.fogColor.value,xh(n)),x.isFog?(y.fogNear.value=x.near,y.fogFar.value=x.far):x.isFogExp2&&(y.fogDensity.value=x.density)}function r(y,x,L,S,I){x.isMeshBasicMaterial||x.isMeshLambertMaterial?o(y,x):x.isMeshToonMaterial?(o(y,x),m(y,x)):x.isMeshPhongMaterial?(o(y,x),p(y,x)):x.isMeshStandardMaterial?(o(y,x),_(y,x),x.isMeshPhysicalMaterial&&v(y,x,I)):x.isMeshMatcapMaterial?(o(y,x),M(y,x)):x.isMeshDepthMaterial?o(y,x):x.isMeshDistanceMaterial?(o(y,x),T(y,x)):x.isMeshNormalMaterial?o(y,x):x.isLineBasicMaterial?(c(y,x),x.isLineDashedMaterial&&l(y,x)):x.isPointsMaterial?u(y,x,L,S):x.isSpriteMaterial?f(y,x):x.isShadowMaterial?(y.color.value.copy(x.color),y.opacity.value=x.opacity):x.isShaderMaterial&&(x.uniformsNeedUpdate=!1)}function o(y,x){y.opacity.value=x.opacity,x.color&&y.diffuse.value.copy(x.color),x.emissive&&y.emissive.value.copy(x.emissive).multiplyScalar(x.emissiveIntensity),x.map&&(y.map.value=x.map,e(x.map,y.mapTransform)),x.alphaMap&&(y.alphaMap.value=x.alphaMap,e(x.alphaMap,y.alphaMapTransform)),x.bumpMap&&(y.bumpMap.value=x.bumpMap,e(x.bumpMap,y.bumpMapTransform),y.bumpScale.value=x.bumpScale,x.side===nn&&(y.bumpScale.value*=-1)),x.normalMap&&(y.normalMap.value=x.normalMap,e(x.normalMap,y.normalMapTransform),y.normalScale.value.copy(x.normalScale),x.side===nn&&y.normalScale.value.negate()),x.displacementMap&&(y.displacementMap.value=x.displacementMap,e(x.displacementMap,y.displacementMapTransform),y.displacementScale.value=x.displacementScale,y.displacementBias.value=x.displacementBias),x.emissiveMap&&(y.emissiveMap.value=x.emissiveMap,e(x.emissiveMap,y.emissiveMapTransform)),x.specularMap&&(y.specularMap.value=x.specularMap,e(x.specularMap,y.specularMapTransform)),x.alphaTest>0&&(y.alphaTest.value=x.alphaTest);let L=t.get(x).envMap;if(L&&(y.envMap.value=L,y.flipEnvMap.value=L.isCubeTexture&&L.isRenderTargetTexture===!1?-1:1,y.reflectivity.value=x.reflectivity,y.ior.value=x.ior,y.refractionRatio.value=x.refractionRatio),x.lightMap){y.lightMap.value=x.lightMap;let S=n._useLegacyLights===!0?Math.PI:1;y.lightMapIntensity.value=x.lightMapIntensity*S,e(x.lightMap,y.lightMapTransform)}x.aoMap&&(y.aoMap.value=x.aoMap,y.aoMapIntensity.value=x.aoMapIntensity,e(x.aoMap,y.aoMapTransform))}function c(y,x){y.diffuse.value.copy(x.color),y.opacity.value=x.opacity,x.map&&(y.map.value=x.map,e(x.map,y.mapTransform))}function l(y,x){y.dashSize.value=x.dashSize,y.totalSize.value=x.dashSize+x.gapSize,y.scale.value=x.scale}function u(y,x,L,S){y.diffuse.value.copy(x.color),y.opacity.value=x.opacity,y.size.value=x.size*L,y.scale.value=S*.5,x.map&&(y.map.value=x.map,e(x.map,y.uvTransform)),x.alphaMap&&(y.alphaMap.value=x.alphaMap,e(x.alphaMap,y.alphaMapTransform)),x.alphaTest>0&&(y.alphaTest.value=x.alphaTest)}function f(y,x){y.diffuse.value.copy(x.color),y.opacity.value=x.opacity,y.rotation.value=x.rotation,x.map&&(y.map.value=x.map,e(x.map,y.mapTransform)),x.alphaMap&&(y.alphaMap.value=x.alphaMap,e(x.alphaMap,y.alphaMapTransform)),x.alphaTest>0&&(y.alphaTest.value=x.alphaTest)}function p(y,x){y.specular.value.copy(x.specular),y.shininess.value=Math.max(x.shininess,1e-4)}function m(y,x){x.gradientMap&&(y.gradientMap.value=x.gradientMap)}function _(y,x){y.metalness.value=x.metalness,x.metalnessMap&&(y.metalnessMap.value=x.metalnessMap,e(x.metalnessMap,y.metalnessMapTransform)),y.roughness.value=x.roughness,x.roughnessMap&&(y.roughnessMap.value=x.roughnessMap,e(x.roughnessMap,y.roughnessMapTransform)),t.get(x).envMap&&(y.envMapIntensity.value=x.envMapIntensity)}function v(y,x,L){y.ior.value=x.ior,x.sheen>0&&(y.sheenColor.value.copy(x.sheenColor).multiplyScalar(x.sheen),y.sheenRoughness.value=x.sheenRoughness,x.sheenColorMap&&(y.sheenColorMap.value=x.sheenColorMap,e(x.sheenColorMap,y.sheenColorMapTransform)),x.sheenRoughnessMap&&(y.sheenRoughnessMap.value=x.sheenRoughnessMap,e(x.sheenRoughnessMap,y.sheenRoughnessMapTransform))),x.clearcoat>0&&(y.clearcoat.value=x.clearcoat,y.clearcoatRoughness.value=x.clearcoatRoughness,x.clearcoatMap&&(y.clearcoatMap.value=x.clearcoatMap,e(x.clearcoatMap,y.clearcoatMapTransform)),x.clearcoatRoughnessMap&&(y.clearcoatRoughnessMap.value=x.clearcoatRoughnessMap,e(x.clearcoatRoughnessMap,y.clearcoatRoughnessMapTransform)),x.clearcoatNormalMap&&(y.clearcoatNormalMap.value=x.clearcoatNormalMap,e(x.clearcoatNormalMap,y.clearcoatNormalMapTransform),y.clearcoatNormalScale.value.copy(x.clearcoatNormalScale),x.side===nn&&y.clearcoatNormalScale.value.negate())),x.iridescence>0&&(y.iridescence.value=x.iridescence,y.iridescenceIOR.value=x.iridescenceIOR,y.iridescenceThicknessMinimum.value=x.iridescenceThicknessRange[0],y.iridescenceThicknessMaximum.value=x.iridescenceThicknessRange[1],x.iridescenceMap&&(y.iridescenceMap.value=x.iridescenceMap,e(x.iridescenceMap,y.iridescenceMapTransform)),x.iridescenceThicknessMap&&(y.iridescenceThicknessMap.value=x.iridescenceThicknessMap,e(x.iridescenceThicknessMap,y.iridescenceThicknessMapTransform))),x.transmission>0&&(y.transmission.value=x.transmission,y.transmissionSamplerMap.value=L.texture,y.transmissionSamplerSize.value.set(L.width,L.height),x.transmissionMap&&(y.transmissionMap.value=x.transmissionMap,e(x.transmissionMap,y.transmissionMapTransform)),y.thickness.value=x.thickness,x.thicknessMap&&(y.thicknessMap.value=x.thicknessMap,e(x.thicknessMap,y.thicknessMapTransform)),y.attenuationDistance.value=x.attenuationDistance,y.attenuationColor.value.copy(x.attenuationColor)),x.anisotropy>0&&(y.anisotropyVector.value.set(x.anisotropy*Math.cos(x.anisotropyRotation),x.anisotropy*Math.sin(x.anisotropyRotation)),x.anisotropyMap&&(y.anisotropyMap.value=x.anisotropyMap,e(x.anisotropyMap,y.anisotropyMapTransform))),y.specularIntensity.value=x.specularIntensity,y.specularColor.value.copy(x.specularColor),x.specularColorMap&&(y.specularColorMap.value=x.specularColorMap,e(x.specularColorMap,y.specularColorMapTransform)),x.specularIntensityMap&&(y.specularIntensityMap.value=x.specularIntensityMap,e(x.specularIntensityMap,y.specularIntensityMapTransform))}function M(y,x){x.matcap&&(y.matcap.value=x.matcap)}function T(y,x){let L=t.get(x).light;y.referencePosition.value.setFromMatrixPosition(L.matrixWorld),y.nearDistance.value=L.shadow.camera.near,y.farDistance.value=L.shadow.camera.far}return{refreshFogUniforms:i,refreshMaterialUniforms:r}}function v0(n,t,e,i){let r={},o={},c=[],l=e.isWebGL2?n.getParameter(n.MAX_UNIFORM_BUFFER_BINDINGS):0;function u(L,S){let I=S.program;i.uniformBlockBinding(L,I)}function f(L,S){let I=r[L.id];I===void 0&&(M(L),I=p(L),r[L.id]=I,L.addEventListener("dispose",y));let H=S.program;i.updateUBOMapping(L,H);let F=t.render.frame;o[L.id]!==F&&(_(L),o[L.id]=F)}function p(L){let S=m();L.__bindingPointIndex=S;let I=n.createBuffer(),H=L.__size,F=L.usage;return n.bindBuffer(n.UNIFORM_BUFFER,I),n.bufferData(n.UNIFORM_BUFFER,H,F),n.bindBuffer(n.UNIFORM_BUFFER,null),n.bindBufferBase(n.UNIFORM_BUFFER,S,I),I}function m(){for(let L=0;L<l;L++)if(c.indexOf(L)===-1)return c.push(L),L;return console.error("THREE.WebGLRenderer: Maximum number of simultaneously usable uniforms groups reached."),0}function _(L){let S=r[L.id],I=L.uniforms,H=L.__cache;n.bindBuffer(n.UNIFORM_BUFFER,S);for(let F=0,B=I.length;F<B;F++){let et=Array.isArray(I[F])?I[F]:[I[F]];for(let ft=0,E=et.length;ft<E;ft++){let w=et[ft];if(v(w,F,ft,H)===!0){let J=w.__offset,j=Array.isArray(w.value)?w.value:[w.value],U=0;for(let O=0;O<j.length;O++){let q=j[O],N=T(q);typeof q=="number"||typeof q=="boolean"?(w.__data[0]=q,n.bufferSubData(n.UNIFORM_BUFFER,J+U,w.__data)):q.isMatrix3?(w.__data[0]=q.elements[0],w.__data[1]=q.elements[1],w.__data[2]=q.elements[2],w.__data[3]=0,w.__data[4]=q.elements[3],w.__data[5]=q.elements[4],w.__data[6]=q.elements[5],w.__data[7]=0,w.__data[8]=q.elements[6],w.__data[9]=q.elements[7],w.__data[10]=q.elements[8],w.__data[11]=0):(q.toArray(w.__data,U),U+=N.storage/Float32Array.BYTES_PER_ELEMENT)}n.bufferSubData(n.UNIFORM_BUFFER,J,w.__data)}}}n.bindBuffer(n.UNIFORM_BUFFER,null)}function v(L,S,I,H){let F=L.value,B=S+"_"+I;if(H[B]===void 0)return typeof F=="number"||typeof F=="boolean"?H[B]=F:H[B]=F.clone(),!0;{let et=H[B];if(typeof F=="number"||typeof F=="boolean"){if(et!==F)return H[B]=F,!0}else if(et.equals(F)===!1)return et.copy(F),!0}return!1}function M(L){let S=L.uniforms,I=0,H=16;for(let B=0,et=S.length;B<et;B++){let ft=Array.isArray(S[B])?S[B]:[S[B]];for(let E=0,w=ft.length;E<w;E++){let J=ft[E],j=Array.isArray(J.value)?J.value:[J.value];for(let U=0,O=j.length;U<O;U++){let q=j[U],N=T(q),P=I%H;P!==0&&H-P<N.boundary&&(I+=H-P),J.__data=new Float32Array(N.storage/Float32Array.BYTES_PER_ELEMENT),J.__offset=I,I+=N.storage}}}let F=I%H;return F>0&&(I+=H-F),L.__size=I,L.__cache={},this}function T(L){let S={boundary:0,storage:0};return typeof L=="number"||typeof L=="boolean"?(S.boundary=4,S.storage=4):L.isVector2?(S.boundary=8,S.storage=8):L.isVector3||L.isColor?(S.boundary=16,S.storage=12):L.isVector4?(S.boundary=16,S.storage=16):L.isMatrix3?(S.boundary=48,S.storage=48):L.isMatrix4?(S.boundary=64,S.storage=64):L.isTexture?console.warn("THREE.WebGLRenderer: Texture samplers can not be part of an uniforms group."):console.warn("THREE.WebGLRenderer: Unsupported uniform value type.",L),S}function y(L){let S=L.target;S.removeEventListener("dispose",y);let I=c.indexOf(S.__bindingPointIndex);c.splice(I,1),n.deleteBuffer(r[S.id]),delete r[S.id],delete o[S.id]}function x(){for(let L in r)n.deleteBuffer(r[L]);c=[],r={},o={}}return{bind:u,update:f,dispose:x}}var ks=class{constructor(t={}){let{canvas:e=Af(),context:i=null,depth:r=!0,stencil:o=!0,alpha:c=!1,antialias:l=!1,premultipliedAlpha:u=!0,preserveDrawingBuffer:f=!1,powerPreference:p="default",failIfMajorPerformanceCaveat:m=!1}=t;this.isWebGLRenderer=!0;let _;i!==null?_=i.getContextAttributes().alpha:_=c;let v=new Uint32Array(4),M=new Int32Array(4),T=null,y=null,x=[],L=[];this.domElement=e,this.debug={checkShaderErrors:!0,onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this._outputColorSpace=De,this._useLegacyLights=!1,this.toneMapping=Qn,this.toneMappingExposure=1;let S=this,I=!1,H=0,F=0,B=null,et=-1,ft=null,E=new ke,w=new ke,J=null,j=new ie(0),U=0,O=e.width,q=e.height,N=1,P=null,W=null,Z=new ke(0,0,O,q),K=new ke(0,0,O,q),$=!1,Tt=new zs,nt=!1,dt=!1,mt=null,At=new ve,Pt=new bt,wt=new Y,kt={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0};function Ut(){return B===null?N:1}let k=i;function St(D,tt){for(let ot=0;ot<D.length;ot++){let lt=D[ot],rt=e.getContext(lt,tt);if(rt!==null)return rt}return null}try{let D={alpha:!0,depth:r,stencil:o,antialias:l,premultipliedAlpha:u,preserveDrawingBuffer:f,powerPreference:p,failIfMajorPerformanceCaveat:m};if("setAttribute"in e&&e.setAttribute("data-engine","three.js r161"),e.addEventListener("webglcontextlost",Xt,!1),e.addEventListener("webglcontextrestored",z,!1),e.addEventListener("webglcontextcreationerror",Et,!1),k===null){let tt=["webgl2","webgl","experimental-webgl"];if(S.isWebGL1Renderer===!0&&tt.shift(),k=St(tt,D),k===null)throw St(tt)?new Error("Error creating WebGL context with your selected attributes."):new Error("Error creating WebGL context.")}typeof WebGLRenderingContext<"u"&&k instanceof WebGLRenderingContext&&console.warn("THREE.WebGLRenderer: WebGL 1 support was deprecated in r153 and will be removed in r163."),k.getShaderPrecisionFormat===void 0&&(k.getShaderPrecisionFormat=function(){return{rangeMin:1,rangeMax:1,precision:1}})}catch(D){throw console.error("THREE.WebGLRenderer: "+D.message),D}let ct,vt,ht,zt,It,R,A,Q,st,at,ut,Lt,_t,Ct,Vt,qt,gt,te,ee,$t,Gt,Ft,Dt,V;function yt(){ct=new Fm(k),vt=new Rm(k,ct,t),ct.init(vt),Ft=new m0(k,ct,vt),ht=new d0(k,ct,vt),zt=new km(k),It=new e0,R=new p0(k,ct,ht,It,vt,Ft,zt),A=new Dm(S),Q=new Um(S),st=new Zf(k,vt),Dt=new Cm(k,ct,st,vt),at=new Bm(k,st,zt,Dt),ut=new Xm(k,at,st,zt),ee=new Gm(k,vt,R),qt=new Lm(It),Lt=new t0(S,A,Q,ct,vt,Dt,qt),_t=new x0(S,It),Ct=new i0,Vt=new c0(ct,vt),te=new Pm(S,A,Q,ht,ut,_,u),gt=new f0(S,ut,vt),V=new v0(k,zt,vt,ht),$t=new Im(k,ct,zt,vt),Gt=new zm(k,ct,zt,vt),zt.programs=Lt.programs,S.capabilities=vt,S.extensions=ct,S.properties=It,S.renderLists=Ct,S.shadowMap=gt,S.state=ht,S.info=zt}yt();let Nt=new Ia(S,k);this.xr=Nt,this.getContext=function(){return k},this.getContextAttributes=function(){return k.getContextAttributes()},this.forceContextLoss=function(){let D=ct.get("WEBGL_lose_context");D&&D.loseContext()},this.forceContextRestore=function(){let D=ct.get("WEBGL_lose_context");D&&D.restoreContext()},this.getPixelRatio=function(){return N},this.setPixelRatio=function(D){D!==void 0&&(N=D,this.setSize(O,q,!1))},this.getSize=function(D){return D.set(O,q)},this.setSize=function(D,tt,ot=!0){if(Nt.isPresenting){console.warn("THREE.WebGLRenderer: Can't change size while VR device is presenting.");return}O=D,q=tt,e.width=Math.floor(D*N),e.height=Math.floor(tt*N),ot===!0&&(e.style.width=D+"px",e.style.height=tt+"px"),this.setViewport(0,0,D,tt)},this.getDrawingBufferSize=function(D){return D.set(O*N,q*N).floor()},this.setDrawingBufferSize=function(D,tt,ot){O=D,q=tt,N=ot,e.width=Math.floor(D*ot),e.height=Math.floor(tt*ot),this.setViewport(0,0,D,tt)},this.getCurrentViewport=function(D){return D.copy(E)},this.getViewport=function(D){return D.copy(Z)},this.setViewport=function(D,tt,ot,lt){D.isVector4?Z.set(D.x,D.y,D.z,D.w):Z.set(D,tt,ot,lt),ht.viewport(E.copy(Z).multiplyScalar(N).floor())},this.getScissor=function(D){return D.copy(K)},this.setScissor=function(D,tt,ot,lt){D.isVector4?K.set(D.x,D.y,D.z,D.w):K.set(D,tt,ot,lt),ht.scissor(w.copy(K).multiplyScalar(N).floor())},this.getScissorTest=function(){return $},this.setScissorTest=function(D){ht.setScissorTest($=D)},this.setOpaqueSort=function(D){P=D},this.setTransparentSort=function(D){W=D},this.getClearColor=function(D){return D.copy(te.getClearColor())},this.setClearColor=function(){te.setClearColor.apply(te,arguments)},this.getClearAlpha=function(){return te.getClearAlpha()},this.setClearAlpha=function(){te.setClearAlpha.apply(te,arguments)},this.clear=function(D=!0,tt=!0,ot=!0){let lt=0;if(D){let rt=!1;if(B!==null){let Bt=B.texture.format;rt=Bt===hh||Bt===ch||Bt===lh}if(rt){let Bt=B.texture.type,Wt=Bt===ti||Bt===$n||Bt===tl||Bt===_i||Bt===oh||Bt===ah,Jt=te.getClearColor(),Zt=te.getClearAlpha(),se=Jt.r,jt=Jt.g,ne=Jt.b;Wt?(v[0]=se,v[1]=jt,v[2]=ne,v[3]=Zt,k.clearBufferuiv(k.COLOR,0,v)):(M[0]=se,M[1]=jt,M[2]=ne,M[3]=Zt,k.clearBufferiv(k.COLOR,0,M))}else lt|=k.COLOR_BUFFER_BIT}tt&&(lt|=k.DEPTH_BUFFER_BIT),ot&&(lt|=k.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),k.clear(lt)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.dispose=function(){e.removeEventListener("webglcontextlost",Xt,!1),e.removeEventListener("webglcontextrestored",z,!1),e.removeEventListener("webglcontextcreationerror",Et,!1),Ct.dispose(),Vt.dispose(),It.dispose(),A.dispose(),Q.dispose(),ut.dispose(),Dt.dispose(),V.dispose(),Lt.dispose(),Nt.dispose(),Nt.removeEventListener("sessionstart",Re),Nt.removeEventListener("sessionend",fe),mt&&(mt.dispose(),mt=null),be.stop()};function Xt(D){D.preventDefault(),console.log("THREE.WebGLRenderer: Context Lost."),I=!0}function z(){console.log("THREE.WebGLRenderer: Context Restored."),I=!1;let D=zt.autoReset,tt=gt.enabled,ot=gt.autoUpdate,lt=gt.needsUpdate,rt=gt.type;yt(),zt.autoReset=D,gt.enabled=tt,gt.autoUpdate=ot,gt.needsUpdate=lt,gt.type=rt}function Et(D){console.error("THREE.WebGLRenderer: A WebGL context could not be created. Reason: ",D.statusMessage)}function Mt(D){let tt=D.target;tt.removeEventListener("dispose",Mt),Ht(tt)}function Ht(D){Yt(D),It.remove(D)}function Yt(D){let tt=It.get(D).programs;tt!==void 0&&(tt.forEach(function(ot){Lt.releaseProgram(ot)}),D.isShaderMaterial&&Lt.releaseShaderCache(D))}this.renderBufferDirect=function(D,tt,ot,lt,rt,Bt){tt===null&&(tt=kt);let Wt=rt.isMesh&&rt.matrixWorld.determinant()<0,Jt=To(D,tt,ot,lt,rt);ht.setMaterial(lt,Wt);let Zt=ot.index,se=1;if(lt.wireframe===!0){if(Zt=at.getWireframeAttribute(ot),Zt===void 0)return;se=2}let jt=ot.drawRange,ne=ot.attributes.position,Te=jt.start*se,qe=(jt.start+jt.count)*se;Bt!==null&&(Te=Math.max(Te,Bt.start*se),qe=Math.min(qe,(Bt.start+Bt.count)*se)),Zt!==null?(Te=Math.max(Te,0),qe=Math.min(qe,Zt.count)):ne!=null&&(Te=Math.max(Te,0),qe=Math.min(qe,ne.count));let Pe=qe-Te;if(Pe<0||Pe===1/0)return;Dt.setup(rt,lt,Jt,ot,Zt);let pn,ye=$t;if(Zt!==null&&(pn=st.get(Zt),ye=Gt,ye.setIndex(pn)),rt.isMesh)lt.wireframe===!0?(ht.setLineWidth(lt.wireframeLinewidth*Ut()),ye.setMode(k.LINES)):ye.setMode(k.TRIANGLES);else if(rt.isLine){let re=lt.linewidth;re===void 0&&(re=1),ht.setLineWidth(re*Ut()),rt.isLineSegments?ye.setMode(k.LINES):rt.isLineLoop?ye.setMode(k.LINE_LOOP):ye.setMode(k.LINE_STRIP)}else rt.isPoints?ye.setMode(k.POINTS):rt.isSprite&&ye.setMode(k.TRIANGLES);if(rt.isBatchedMesh)ye.renderMultiDraw(rt._multiDrawStarts,rt._multiDrawCounts,rt._multiDrawCount);else if(rt.isInstancedMesh)ye.renderInstances(Te,Pe,rt.count);else if(ot.isInstancedBufferGeometry){let re=ot._maxInstanceCount!==void 0?ot._maxInstanceCount:1/0,Le=Math.min(ot.instanceCount,re);ye.renderInstances(Te,Pe,Le)}else ye.render(Te,Pe)};function ue(D,tt,ot){D.transparent===!0&&D.side===We&&D.forceSinglePass===!1?(D.side=nn,D.needsUpdate=!0,Li(D,tt,ot),D.side=ei,D.needsUpdate=!0,Li(D,tt,ot),D.side=We):Li(D,tt,ot)}this.compile=function(D,tt,ot=null){ot===null&&(ot=D),y=Vt.get(ot),y.init(),L.push(y),ot.traverseVisible(function(rt){rt.isLight&&rt.layers.test(tt.layers)&&(y.pushLight(rt),rt.castShadow&&y.pushShadow(rt))}),D!==ot&&D.traverseVisible(function(rt){rt.isLight&&rt.layers.test(tt.layers)&&(y.pushLight(rt),rt.castShadow&&y.pushShadow(rt))}),y.setupLights(S._useLegacyLights);let lt=new Set;return D.traverse(function(rt){let Bt=rt.material;if(Bt)if(Array.isArray(Bt))for(let Wt=0;Wt<Bt.length;Wt++){let Jt=Bt[Wt];ue(Jt,ot,rt),lt.add(Jt)}else ue(Bt,ot,rt),lt.add(Bt)}),L.pop(),y=null,lt},this.compileAsync=function(D,tt,ot=null){let lt=this.compile(D,tt,ot);return new Promise(rt=>{function Bt(){if(lt.forEach(function(Wt){It.get(Wt).currentProgram.isReady()&&lt.delete(Wt)}),lt.size===0){rt(D);return}setTimeout(Bt,10)}ct.get("KHR_parallel_shader_compile")!==null?Bt():setTimeout(Bt,10)})};let ae=null;function pe(D){ae&&ae(D)}function Re(){be.stop()}function fe(){be.start()}let be=new vh;be.setAnimationLoop(pe),typeof self<"u"&&be.setContext(self),this.setAnimationLoop=function(D){ae=D,Nt.setAnimationLoop(D),D===null?be.stop():be.start()},Nt.addEventListener("sessionstart",Re),Nt.addEventListener("sessionend",fe),this.render=function(D,tt){if(tt!==void 0&&tt.isCamera!==!0){console.error("THREE.WebGLRenderer.render: camera is not an instance of THREE.Camera.");return}if(I===!0)return;D.matrixWorldAutoUpdate===!0&&D.updateMatrixWorld(),tt.parent===null&&tt.matrixWorldAutoUpdate===!0&&tt.updateMatrixWorld(),Nt.enabled===!0&&Nt.isPresenting===!0&&(Nt.cameraAutoUpdate===!0&&Nt.updateCamera(tt),tt=Nt.getCamera()),D.isScene===!0&&D.onBeforeRender(S,D,tt,B),y=Vt.get(D,L.length),y.init(),L.push(y),At.multiplyMatrices(tt.projectionMatrix,tt.matrixWorldInverse),Tt.setFromProjectionMatrix(At),dt=this.localClippingEnabled,nt=qt.init(this.clippingPlanes,dt),T=Ct.get(D,x.length),T.init(),x.push(T),He(D,tt,0,S.sortObjects),T.finish(),S.sortObjects===!0&&T.sort(P,W),this.info.render.frame++,nt===!0&&qt.beginShadows();let ot=y.state.shadowsArray;if(gt.render(ot,D,tt),nt===!0&&qt.endShadows(),this.info.autoReset===!0&&this.info.reset(),(Nt.enabled===!1||Nt.isPresenting===!1||Nt.hasDepthSensing()===!1)&&te.render(T,D),y.setupLights(S._useLegacyLights),tt.isArrayCamera){let lt=tt.cameras;for(let rt=0,Bt=lt.length;rt<Bt;rt++){let Wt=lt[rt];Qs(T,D,Wt,Wt.viewport)}}else Qs(T,D,tt);B!==null&&(R.updateMultisampleRenderTarget(B),R.updateRenderTargetMipmap(B)),D.isScene===!0&&D.onAfterRender(S,D,tt),Dt.resetDefaultState(),et=-1,ft=null,L.pop(),L.length>0?y=L[L.length-1]:y=null,x.pop(),x.length>0?T=x[x.length-1]:T=null};function He(D,tt,ot,lt){if(D.visible===!1)return;if(D.layers.test(tt.layers)){if(D.isGroup)ot=D.renderOrder;else if(D.isLOD)D.autoUpdate===!0&&D.update(tt);else if(D.isLight)y.pushLight(D),D.castShadow&&y.pushShadow(D);else if(D.isSprite){if(!D.frustumCulled||Tt.intersectsSprite(D)){lt&&wt.setFromMatrixPosition(D.matrixWorld).applyMatrix4(At);let Wt=ut.update(D),Jt=D.material;Jt.visible&&T.push(D,Wt,Jt,ot,wt.z,null)}}else if((D.isMesh||D.isLine||D.isPoints)&&(!D.frustumCulled||Tt.intersectsObject(D))){let Wt=ut.update(D),Jt=D.material;if(lt&&(D.boundingSphere!==void 0?(D.boundingSphere===null&&D.computeBoundingSphere(),wt.copy(D.boundingSphere.center)):(Wt.boundingSphere===null&&Wt.computeBoundingSphere(),wt.copy(Wt.boundingSphere.center)),wt.applyMatrix4(D.matrixWorld).applyMatrix4(At)),Array.isArray(Jt)){let Zt=Wt.groups;for(let se=0,jt=Zt.length;se<jt;se++){let ne=Zt[se],Te=Jt[ne.materialIndex];Te&&Te.visible&&T.push(D,Wt,Te,ot,wt.z,ne)}}else Jt.visible&&T.push(D,Wt,Jt,ot,wt.z,null)}}let Bt=D.children;for(let Wt=0,Jt=Bt.length;Wt<Jt;Wt++)He(Bt[Wt],tt,ot,lt)}function Qs(D,tt,ot,lt){let rt=D.opaque,Bt=D.transmissive,Wt=D.transparent;y.setupLightsView(ot),nt===!0&&qt.setGlobalState(S.clippingPlanes,ot),Bt.length>0&&bo(rt,Bt,tt,ot),lt&&ht.viewport(E.copy(lt)),rt.length>0&&Ri(rt,tt,ot),Bt.length>0&&Ri(Bt,tt,ot),Wt.length>0&&Ri(Wt,tt,ot),ht.buffers.depth.setTest(!0),ht.buffers.depth.setMask(!0),ht.buffers.color.setMask(!0),ht.setPolygonOffset(!1)}function bo(D,tt,ot,lt){if((ot.isScene===!0?ot.overrideMaterial:null)!==null)return;let Bt=vt.isWebGL2;mt===null&&(mt=new Gn(1,1,{generateMipmaps:!0,type:ct.has("EXT_color_buffer_half_float")?Os:ti,minFilter:mi,samples:Bt?4:0})),S.getDrawingBufferSize(Pt),Bt?mt.setSize(Pt.x,Pt.y):mt.setSize(kr(Pt.x),kr(Pt.y));let Wt=S.getRenderTarget();S.setRenderTarget(mt),S.getClearColor(j),U=S.getClearAlpha(),U<1&&S.setClearColor(16777215,.5),S.clear();let Jt=S.toneMapping;S.toneMapping=Qn,Ri(D,ot,lt),R.updateMultisampleRenderTarget(mt),R.updateRenderTargetMipmap(mt);let Zt=!1;for(let se=0,jt=tt.length;se<jt;se++){let ne=tt[se],Te=ne.object,qe=ne.geometry,Pe=ne.material,pn=ne.group;if(Pe.side===We&&Te.layers.test(lt.layers)){let ye=Pe.side;Pe.side=nn,Pe.needsUpdate=!0,tr(Te,ot,lt,qe,Pe,pn),Pe.side=ye,Pe.needsUpdate=!0,Zt=!0}}Zt===!0&&(R.updateMultisampleRenderTarget(mt),R.updateRenderTargetMipmap(mt)),S.setRenderTarget(Wt),S.setClearColor(j,U),S.toneMapping=Jt}function Ri(D,tt,ot){let lt=tt.isScene===!0?tt.overrideMaterial:null;for(let rt=0,Bt=D.length;rt<Bt;rt++){let Wt=D[rt],Jt=Wt.object,Zt=Wt.geometry,se=lt===null?Wt.material:lt,jt=Wt.group;Jt.layers.test(ot.layers)&&tr(Jt,tt,ot,Zt,se,jt)}}function tr(D,tt,ot,lt,rt,Bt){D.onBeforeRender(S,tt,ot,lt,rt,Bt),D.modelViewMatrix.multiplyMatrices(ot.matrixWorldInverse,D.matrixWorld),D.normalMatrix.getNormalMatrix(D.modelViewMatrix),rt.onBeforeRender(S,tt,ot,lt,D,Bt),rt.transparent===!0&&rt.side===We&&rt.forceSinglePass===!1?(rt.side=nn,rt.needsUpdate=!0,S.renderBufferDirect(ot,tt,lt,rt,D,Bt),rt.side=ei,rt.needsUpdate=!0,S.renderBufferDirect(ot,tt,lt,rt,D,Bt),rt.side=We):S.renderBufferDirect(ot,tt,lt,rt,D,Bt),D.onAfterRender(S,tt,ot,lt,rt,Bt)}function Li(D,tt,ot){tt.isScene!==!0&&(tt=kt);let lt=It.get(D),rt=y.state.lights,Bt=y.state.shadowsArray,Wt=rt.state.version,Jt=Lt.getParameters(D,rt.state,Bt,tt,ot),Zt=Lt.getProgramCacheKey(Jt),se=lt.programs;lt.environment=D.isMeshStandardMaterial?tt.environment:null,lt.fog=tt.fog,lt.envMap=(D.isMeshStandardMaterial?Q:A).get(D.envMap||lt.environment),se===void 0&&(D.addEventListener("dispose",Mt),se=new Map,lt.programs=se);let jt=se.get(Zt);if(jt!==void 0){if(lt.currentProgram===jt&&lt.lightsStateVersion===Wt)return nr(D,Jt),jt}else Jt.uniforms=Lt.getUniforms(D),D.onBuild(ot,Jt,S),D.onBeforeCompile(Jt,S),jt=Lt.acquireProgram(Jt,Zt),se.set(Zt,jt),lt.uniforms=Jt.uniforms;let ne=lt.uniforms;return(!D.isShaderMaterial&&!D.isRawShaderMaterial||D.clipping===!0)&&(ne.clippingPlanes=qt.uniform),nr(D,Jt),lt.needsLights=wo(D),lt.lightsStateVersion=Wt,lt.needsLights&&(ne.ambientLightColor.value=rt.state.ambient,ne.lightProbe.value=rt.state.probe,ne.directionalLights.value=rt.state.directional,ne.directionalLightShadows.value=rt.state.directionalShadow,ne.spotLights.value=rt.state.spot,ne.spotLightShadows.value=rt.state.spotShadow,ne.rectAreaLights.value=rt.state.rectArea,ne.ltc_1.value=rt.state.rectAreaLTC1,ne.ltc_2.value=rt.state.rectAreaLTC2,ne.pointLights.value=rt.state.point,ne.pointLightShadows.value=rt.state.pointShadow,ne.hemisphereLights.value=rt.state.hemi,ne.directionalShadowMap.value=rt.state.directionalShadowMap,ne.directionalShadowMatrix.value=rt.state.directionalShadowMatrix,ne.spotShadowMap.value=rt.state.spotShadowMap,ne.spotLightMatrix.value=rt.state.spotLightMatrix,ne.spotLightMap.value=rt.state.spotLightMap,ne.pointShadowMap.value=rt.state.pointShadowMap,ne.pointShadowMatrix.value=rt.state.pointShadowMatrix),lt.currentProgram=jt,lt.uniformsList=null,jt}function er(D){if(D.uniformsList===null){let tt=D.currentProgram.getUniforms();D.uniformsList=rs.seqWithValue(tt.seq,D.uniforms)}return D.uniformsList}function nr(D,tt){let ot=It.get(D);ot.outputColorSpace=tt.outputColorSpace,ot.batching=tt.batching,ot.instancing=tt.instancing,ot.instancingColor=tt.instancingColor,ot.skinning=tt.skinning,ot.morphTargets=tt.morphTargets,ot.morphNormals=tt.morphNormals,ot.morphColors=tt.morphColors,ot.morphTargetsCount=tt.morphTargetsCount,ot.numClippingPlanes=tt.numClippingPlanes,ot.numIntersection=tt.numClipIntersection,ot.vertexAlphas=tt.vertexAlphas,ot.vertexTangents=tt.vertexTangents,ot.toneMapping=tt.toneMapping}function To(D,tt,ot,lt,rt){tt.isScene!==!0&&(tt=kt),R.resetTextureUnits();let Bt=tt.fog,Wt=lt.isMeshStandardMaterial?tt.environment:null,Jt=B===null?S.outputColorSpace:B.isXRRenderTarget===!0?B.texture.colorSpace:Hn,Zt=(lt.isMeshStandardMaterial?Q:A).get(lt.envMap||Wt),se=lt.vertexColors===!0&&!!ot.attributes.color&&ot.attributes.color.itemSize===4,jt=!!ot.attributes.tangent&&(!!lt.normalMap||lt.anisotropy>0),ne=!!ot.morphAttributes.position,Te=!!ot.morphAttributes.normal,qe=!!ot.morphAttributes.color,Pe=Qn;lt.toneMapped&&(B===null||B.isXRRenderTarget===!0)&&(Pe=S.toneMapping);let pn=ot.morphAttributes.position||ot.morphAttributes.normal||ot.morphAttributes.color,ye=pn!==void 0?pn.length:0,re=It.get(lt),Le=y.state.lights;if(nt===!0&&(dt===!0||D!==ft)){let Qe=D===ft&&lt.id===et;qt.setState(lt,D,Qe)}let Me=!1;lt.version===re.__version?(re.needsLights&&re.lightsStateVersion!==Le.state.version||re.outputColorSpace!==Jt||rt.isBatchedMesh&&re.batching===!1||!rt.isBatchedMesh&&re.batching===!0||rt.isInstancedMesh&&re.instancing===!1||!rt.isInstancedMesh&&re.instancing===!0||rt.isSkinnedMesh&&re.skinning===!1||!rt.isSkinnedMesh&&re.skinning===!0||rt.isInstancedMesh&&re.instancingColor===!0&&rt.instanceColor===null||rt.isInstancedMesh&&re.instancingColor===!1&&rt.instanceColor!==null||re.envMap!==Zt||lt.fog===!0&&re.fog!==Bt||re.numClippingPlanes!==void 0&&(re.numClippingPlanes!==qt.numPlanes||re.numIntersection!==qt.numIntersection)||re.vertexAlphas!==se||re.vertexTangents!==jt||re.morphTargets!==ne||re.morphNormals!==Te||re.morphColors!==qe||re.toneMapping!==Pe||vt.isWebGL2===!0&&re.morphTargetsCount!==ye)&&(Me=!0):(Me=!0,re.__version=lt.version);let Rn=re.currentProgram;Me===!0&&(Rn=Li(lt,tt,rt));let ir=!1,Qt=!1,Di=!1,Fe=Rn.getUniforms(),Ln=re.uniforms;if(ht.useProgram(Rn.program)&&(ir=!0,Qt=!0,Di=!0),lt.id!==et&&(et=lt.id,Qt=!0),ir||ft!==D){Fe.setValue(k,"projectionMatrix",D.projectionMatrix),Fe.setValue(k,"viewMatrix",D.matrixWorldInverse);let Qe=Fe.map.cameraPosition;Qe!==void 0&&Qe.setValue(k,wt.setFromMatrixPosition(D.matrixWorld)),vt.logarithmicDepthBuffer&&Fe.setValue(k,"logDepthBufFC",2/(Math.log(D.far+1)/Math.LN2)),(lt.isMeshPhongMaterial||lt.isMeshToonMaterial||lt.isMeshLambertMaterial||lt.isMeshBasicMaterial||lt.isMeshStandardMaterial||lt.isShaderMaterial)&&Fe.setValue(k,"isOrthographic",D.isOrthographicCamera===!0),ft!==D&&(ft=D,Qt=!0,Di=!0)}if(rt.isSkinnedMesh){Fe.setOptional(k,rt,"bindMatrix"),Fe.setOptional(k,rt,"bindMatrixInverse");let Qe=rt.skeleton;Qe&&(vt.floatVertexTextures?(Qe.boneTexture===null&&Qe.computeBoneTexture(),Fe.setValue(k,"boneTexture",Qe.boneTexture,R)):console.warn("THREE.WebGLRenderer: SkinnedMesh can only be used with WebGL 2. With WebGL 1 OES_texture_float and vertex textures support is required."))}rt.isBatchedMesh&&(Fe.setOptional(k,rt,"batchingTexture"),Fe.setValue(k,"batchingTexture",rt._matricesTexture,R));let Ts=ot.morphAttributes;if((Ts.position!==void 0||Ts.normal!==void 0||Ts.color!==void 0&&vt.isWebGL2===!0)&&ee.update(rt,ot,Rn),(Qt||re.receiveShadow!==rt.receiveShadow)&&(re.receiveShadow=rt.receiveShadow,Fe.setValue(k,"receiveShadow",rt.receiveShadow)),lt.isMeshGouraudMaterial&&lt.envMap!==null&&(Ln.envMap.value=Zt,Ln.flipEnvMap.value=Zt.isCubeTexture&&Zt.isRenderTargetTexture===!1?-1:1),Qt&&(Fe.setValue(k,"toneMappingExposure",S.toneMappingExposure),re.needsLights&&Eo(Ln,Di),Bt&&lt.fog===!0&&_t.refreshFogUniforms(Ln,Bt),_t.refreshMaterialUniforms(Ln,lt,N,q,mt),rs.upload(k,er(re),Ln,R)),lt.isShaderMaterial&&lt.uniformsNeedUpdate===!0&&(rs.upload(k,er(re),Ln,R),lt.uniformsNeedUpdate=!1),lt.isSpriteMaterial&&Fe.setValue(k,"center",rt.center),Fe.setValue(k,"modelViewMatrix",rt.modelViewMatrix),Fe.setValue(k,"normalMatrix",rt.normalMatrix),Fe.setValue(k,"modelMatrix",rt.matrixWorld),lt.isShaderMaterial||lt.isRawShaderMaterial){let Qe=lt.uniformsGroups;for(let s=0,a=Qe.length;s<a;s++)if(vt.isWebGL2){let h=Qe[s];V.update(h,Rn),V.bind(h,Rn)}else console.warn("THREE.WebGLRenderer: Uniform Buffer Objects can only be used with WebGL 2.")}return Rn}function Eo(D,tt){D.ambientLightColor.needsUpdate=tt,D.lightProbe.needsUpdate=tt,D.directionalLights.needsUpdate=tt,D.directionalLightShadows.needsUpdate=tt,D.pointLights.needsUpdate=tt,D.pointLightShadows.needsUpdate=tt,D.spotLights.needsUpdate=tt,D.spotLightShadows.needsUpdate=tt,D.rectAreaLights.needsUpdate=tt,D.hemisphereLights.needsUpdate=tt}function wo(D){return D.isMeshLambertMaterial||D.isMeshToonMaterial||D.isMeshPhongMaterial||D.isMeshStandardMaterial||D.isShadowMaterial||D.isShaderMaterial&&D.lights===!0}this.getActiveCubeFace=function(){return H},this.getActiveMipmapLevel=function(){return F},this.getRenderTarget=function(){return B},this.setRenderTargetTextures=function(D,tt,ot){It.get(D.texture).__webglTexture=tt,It.get(D.depthTexture).__webglTexture=ot;let lt=It.get(D);lt.__hasExternalTextures=!0,lt.__hasExternalTextures&&(lt.__autoAllocateDepthBuffer=ot===void 0,lt.__autoAllocateDepthBuffer||ct.has("WEBGL_multisampled_render_to_texture")===!0&&(console.warn("THREE.WebGLRenderer: Render-to-texture extension was disabled because an external texture was provided"),lt.__useRenderToTexture=!1))},this.setRenderTargetFramebuffer=function(D,tt){let ot=It.get(D);ot.__webglFramebuffer=tt,ot.__useDefaultFramebuffer=tt===void 0},this.setRenderTarget=function(D,tt=0,ot=0){B=D,H=tt,F=ot;let lt=!0,rt=null,Bt=!1,Wt=!1;if(D){let Zt=It.get(D);Zt.__useDefaultFramebuffer!==void 0?(ht.bindFramebuffer(k.FRAMEBUFFER,null),lt=!1):Zt.__webglFramebuffer===void 0?R.setupRenderTarget(D):Zt.__hasExternalTextures&&R.rebindTextures(D,It.get(D.texture).__webglTexture,It.get(D.depthTexture).__webglTexture);let se=D.texture;(se.isData3DTexture||se.isDataArrayTexture||se.isCompressedArrayTexture)&&(Wt=!0);let jt=It.get(D).__webglFramebuffer;D.isWebGLCubeRenderTarget?(Array.isArray(jt[tt])?rt=jt[tt][ot]:rt=jt[tt],Bt=!0):vt.isWebGL2&&D.samples>0&&R.useMultisampledRTT(D)===!1?rt=It.get(D).__webglMultisampledFramebuffer:Array.isArray(jt)?rt=jt[ot]:rt=jt,E.copy(D.viewport),w.copy(D.scissor),J=D.scissorTest}else E.copy(Z).multiplyScalar(N).floor(),w.copy(K).multiplyScalar(N).floor(),J=$;if(ht.bindFramebuffer(k.FRAMEBUFFER,rt)&&vt.drawBuffers&&lt&&ht.drawBuffers(D,rt),ht.viewport(E),ht.scissor(w),ht.setScissorTest(J),Bt){let Zt=It.get(D.texture);k.framebufferTexture2D(k.FRAMEBUFFER,k.COLOR_ATTACHMENT0,k.TEXTURE_CUBE_MAP_POSITIVE_X+tt,Zt.__webglTexture,ot)}else if(Wt){let Zt=It.get(D.texture),se=tt||0;k.framebufferTextureLayer(k.FRAMEBUFFER,k.COLOR_ATTACHMENT0,Zt.__webglTexture,ot||0,se)}et=-1},this.readRenderTargetPixels=function(D,tt,ot,lt,rt,Bt,Wt){if(!(D&&D.isWebGLRenderTarget)){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");return}let Jt=It.get(D).__webglFramebuffer;if(D.isWebGLCubeRenderTarget&&Wt!==void 0&&(Jt=Jt[Wt]),Jt){ht.bindFramebuffer(k.FRAMEBUFFER,Jt);try{let Zt=D.texture,se=Zt.format,jt=Zt.type;if(se!==xn&&Ft.convert(se)!==k.getParameter(k.IMPLEMENTATION_COLOR_READ_FORMAT)){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.");return}let ne=jt===Os&&(ct.has("EXT_color_buffer_half_float")||vt.isWebGL2&&ct.has("EXT_color_buffer_float"));if(jt!==ti&&Ft.convert(jt)!==k.getParameter(k.IMPLEMENTATION_COLOR_READ_TYPE)&&!(jt===kn&&(vt.isWebGL2||ct.has("OES_texture_float")||ct.has("WEBGL_color_buffer_float")))&&!ne){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.");return}tt>=0&&tt<=D.width-lt&&ot>=0&&ot<=D.height-rt&&k.readPixels(tt,ot,lt,rt,Ft.convert(se),Ft.convert(jt),Bt)}finally{let Zt=B!==null?It.get(B).__webglFramebuffer:null;ht.bindFramebuffer(k.FRAMEBUFFER,Zt)}}},this.copyFramebufferToTexture=function(D,tt,ot=0){let lt=Math.pow(2,-ot),rt=Math.floor(tt.image.width*lt),Bt=Math.floor(tt.image.height*lt);R.setTexture2D(tt,0),k.copyTexSubImage2D(k.TEXTURE_2D,ot,0,0,D.x,D.y,rt,Bt),ht.unbindTexture()},this.copyTextureToTexture=function(D,tt,ot,lt=0){let rt=tt.image.width,Bt=tt.image.height,Wt=Ft.convert(ot.format),Jt=Ft.convert(ot.type);R.setTexture2D(ot,0),k.pixelStorei(k.UNPACK_FLIP_Y_WEBGL,ot.flipY),k.pixelStorei(k.UNPACK_PREMULTIPLY_ALPHA_WEBGL,ot.premultiplyAlpha),k.pixelStorei(k.UNPACK_ALIGNMENT,ot.unpackAlignment),tt.isDataTexture?k.texSubImage2D(k.TEXTURE_2D,lt,D.x,D.y,rt,Bt,Wt,Jt,tt.image.data):tt.isCompressedTexture?k.compressedTexSubImage2D(k.TEXTURE_2D,lt,D.x,D.y,tt.mipmaps[0].width,tt.mipmaps[0].height,Wt,tt.mipmaps[0].data):k.texSubImage2D(k.TEXTURE_2D,lt,D.x,D.y,Wt,Jt,tt.image),lt===0&&ot.generateMipmaps&&k.generateMipmap(k.TEXTURE_2D),ht.unbindTexture()},this.copyTextureToTexture3D=function(D,tt,ot,lt,rt=0){if(S.isWebGL1Renderer){console.warn("THREE.WebGLRenderer.copyTextureToTexture3D: can only be used with WebGL2.");return}let Bt=D.max.x-D.min.x+1,Wt=D.max.y-D.min.y+1,Jt=D.max.z-D.min.z+1,Zt=Ft.convert(lt.format),se=Ft.convert(lt.type),jt;if(lt.isData3DTexture)R.setTexture3D(lt,0),jt=k.TEXTURE_3D;else if(lt.isDataArrayTexture||lt.isCompressedArrayTexture)R.setTexture2DArray(lt,0),jt=k.TEXTURE_2D_ARRAY;else{console.warn("THREE.WebGLRenderer.copyTextureToTexture3D: only supports THREE.DataTexture3D and THREE.DataTexture2DArray.");return}k.pixelStorei(k.UNPACK_FLIP_Y_WEBGL,lt.flipY),k.pixelStorei(k.UNPACK_PREMULTIPLY_ALPHA_WEBGL,lt.premultiplyAlpha),k.pixelStorei(k.UNPACK_ALIGNMENT,lt.unpackAlignment);let ne=k.getParameter(k.UNPACK_ROW_LENGTH),Te=k.getParameter(k.UNPACK_IMAGE_HEIGHT),qe=k.getParameter(k.UNPACK_SKIP_PIXELS),Pe=k.getParameter(k.UNPACK_SKIP_ROWS),pn=k.getParameter(k.UNPACK_SKIP_IMAGES),ye=ot.isCompressedTexture?ot.mipmaps[rt]:ot.image;k.pixelStorei(k.UNPACK_ROW_LENGTH,ye.width),k.pixelStorei(k.UNPACK_IMAGE_HEIGHT,ye.height),k.pixelStorei(k.UNPACK_SKIP_PIXELS,D.min.x),k.pixelStorei(k.UNPACK_SKIP_ROWS,D.min.y),k.pixelStorei(k.UNPACK_SKIP_IMAGES,D.min.z),ot.isDataTexture||ot.isData3DTexture?k.texSubImage3D(jt,rt,tt.x,tt.y,tt.z,Bt,Wt,Jt,Zt,se,ye.data):ot.isCompressedArrayTexture?(console.warn("THREE.WebGLRenderer.copyTextureToTexture3D: untested support for compressed srcTexture."),k.compressedTexSubImage3D(jt,rt,tt.x,tt.y,tt.z,Bt,Wt,Jt,Zt,ye.data)):k.texSubImage3D(jt,rt,tt.x,tt.y,tt.z,Bt,Wt,Jt,Zt,se,ye),k.pixelStorei(k.UNPACK_ROW_LENGTH,ne),k.pixelStorei(k.UNPACK_IMAGE_HEIGHT,Te),k.pixelStorei(k.UNPACK_SKIP_PIXELS,qe),k.pixelStorei(k.UNPACK_SKIP_ROWS,Pe),k.pixelStorei(k.UNPACK_SKIP_IMAGES,pn),rt===0&&lt.generateMipmaps&&k.generateMipmap(jt),ht.unbindTexture()},this.initTexture=function(D){D.isCubeTexture?R.setTextureCube(D,0):D.isData3DTexture?R.setTexture3D(D,0):D.isDataArrayTexture||D.isCompressedArrayTexture?R.setTexture2DArray(D,0):R.setTexture2D(D,0),ht.unbindTexture()},this.resetState=function(){H=0,F=0,B=null,ht.reset(),Dt.reset()},typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}get coordinateSystem(){return Vn}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(t){this._outputColorSpace=t;let e=this.getContext();e.drawingBufferColorSpace=t===el?"display-p3":"srgb",e.unpackColorSpace=me.workingColorSpace===fo?"display-p3":"srgb"}get outputEncoding(){return console.warn("THREE.WebGLRenderer: Property .outputEncoding has been removed. Use .outputColorSpace instead."),this.outputColorSpace===De?xi:fh}set outputEncoding(t){console.warn("THREE.WebGLRenderer: Property .outputEncoding has been removed. Use .outputColorSpace instead."),this.outputColorSpace=t===xi?De:Hn}get useLegacyLights(){return console.warn("THREE.WebGLRenderer: The property .useLegacyLights has been deprecated. Migrate your lighting according to the following guide: https://discourse.threejs.org/t/updates-to-lighting-in-three-js-r155/53733."),this._useLegacyLights}set useLegacyLights(t){console.warn("THREE.WebGLRenderer: The property .useLegacyLights has been deprecated. Migrate your lighting according to the following guide: https://discourse.threejs.org/t/updates-to-lighting-in-three-js-r155/53733."),this._useLegacyLights=t}},Ra=class extends ks{};Ra.prototype.isWebGL1Renderer=!0;var Qr=class extends Ye{constructor(){super(),this.isScene=!0,this.type="Scene",this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}copy(t,e){return super.copy(t,e),t.background!==null&&(this.background=t.background.clone()),t.environment!==null&&(this.environment=t.environment.clone()),t.fog!==null&&(this.fog=t.fog.clone()),this.backgroundBlurriness=t.backgroundBlurriness,this.backgroundIntensity=t.backgroundIntensity,t.overrideMaterial!==null&&(this.overrideMaterial=t.overrideMaterial.clone()),this.matrixAutoUpdate=t.matrixAutoUpdate,this}toJSON(t){let e=super.toJSON(t);return this.fog!==null&&(e.object.fog=this.fog.toJSON()),this.backgroundBlurriness>0&&(e.object.backgroundBlurriness=this.backgroundBlurriness),this.backgroundIntensity!==1&&(e.object.backgroundIntensity=this.backgroundIntensity),e}};var Mi=class extends ii{constructor(t){super(),this.isLineBasicMaterial=!0,this.type="LineBasicMaterial",this.color=new ie(16777215),this.map=null,this.linewidth=1,this.linecap="round",this.linejoin="round",this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.color.copy(t.color),this.map=t.map,this.linewidth=t.linewidth,this.linecap=t.linecap,this.linejoin=t.linejoin,this.fog=t.fog,this}},Xc=new Y,Wc=new Y,Yc=new ve,na=new vi,Er=new ni,to=class extends Ye{constructor(t=new Ie,e=new Mi){super(),this.isLine=!0,this.type="Line",this.geometry=t,this.material=e,this.updateMorphTargets()}copy(t,e){return super.copy(t,e),this.material=Array.isArray(t.material)?t.material.slice():t.material,this.geometry=t.geometry,this}computeLineDistances(){let t=this.geometry;if(t.index===null){let e=t.attributes.position,i=[0];for(let r=1,o=e.count;r<o;r++)Xc.fromBufferAttribute(e,r-1),Wc.fromBufferAttribute(e,r),i[r]=i[r-1],i[r]+=Xc.distanceTo(Wc);t.setAttribute("lineDistance",new Ne(i,1))}else console.warn("THREE.Line.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.");return this}raycast(t,e){let i=this.geometry,r=this.matrixWorld,o=t.params.Line.threshold,c=i.drawRange;if(i.boundingSphere===null&&i.computeBoundingSphere(),Er.copy(i.boundingSphere),Er.applyMatrix4(r),Er.radius+=o,t.ray.intersectsSphere(Er)===!1)return;Yc.copy(r).invert(),na.copy(t.ray).applyMatrix4(Yc);let l=o/((this.scale.x+this.scale.y+this.scale.z)/3),u=l*l,f=new Y,p=new Y,m=new Y,_=new Y,v=this.isLineSegments?2:1,M=i.index,y=i.attributes.position;if(M!==null){let x=Math.max(0,c.start),L=Math.min(M.count,c.start+c.count);for(let S=x,I=L-1;S<I;S+=v){let H=M.getX(S),F=M.getX(S+1);if(f.fromBufferAttribute(y,H),p.fromBufferAttribute(y,F),na.distanceSqToSegment(f,p,_,m)>u)continue;_.applyMatrix4(this.matrixWorld);let et=t.ray.origin.distanceTo(_);et<t.near||et>t.far||e.push({distance:et,point:m.clone().applyMatrix4(this.matrixWorld),index:S,face:null,faceIndex:null,object:this})}}else{let x=Math.max(0,c.start),L=Math.min(y.count,c.start+c.count);for(let S=x,I=L-1;S<I;S+=v){if(f.fromBufferAttribute(y,S),p.fromBufferAttribute(y,S+1),na.distanceSqToSegment(f,p,_,m)>u)continue;_.applyMatrix4(this.matrixWorld);let F=t.ray.origin.distanceTo(_);F<t.near||F>t.far||e.push({distance:F,point:m.clone().applyMatrix4(this.matrixWorld),index:S,face:null,faceIndex:null,object:this})}}}updateMorphTargets(){let e=this.geometry.morphAttributes,i=Object.keys(e);if(i.length>0){let r=e[i[0]];if(r!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let o=0,c=r.length;o<c;o++){let l=r[o].name||String(o);this.morphTargetInfluences.push(0),this.morphTargetDictionary[l]=o}}}}},qc=new Y,Zc=new Y,eo=class extends to{constructor(t,e){super(t,e),this.isLineSegments=!0,this.type="LineSegments"}computeLineDistances(){let t=this.geometry;if(t.index===null){let e=t.attributes.position,i=[];for(let r=0,o=e.count;r<o;r+=2)qc.fromBufferAttribute(e,r),Zc.fromBufferAttribute(e,r+1),i[r]=r===0?0:i[r-1],i[r+1]=i[r]+qc.distanceTo(Zc);t.setAttribute("lineDistance",new Ne(i,1))}else console.warn("THREE.LineSegments.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.");return this}},no=class extends to{constructor(t,e){super(t,e),this.isLineLoop=!0,this.type="LineLoop"}};var dn=class{constructor(){this.type="Curve",this.arcLengthDivisions=200}getPoint(){return console.warn("THREE.Curve: .getPoint() not implemented."),null}getPointAt(t,e){let i=this.getUtoTmapping(t);return this.getPoint(i,e)}getPoints(t=5){let e=[];for(let i=0;i<=t;i++)e.push(this.getPoint(i/t));return e}getSpacedPoints(t=5){let e=[];for(let i=0;i<=t;i++)e.push(this.getPointAt(i/t));return e}getLength(){let t=this.getLengths();return t[t.length-1]}getLengths(t=this.arcLengthDivisions){if(this.cacheArcLengths&&this.cacheArcLengths.length===t+1&&!this.needsUpdate)return this.cacheArcLengths;this.needsUpdate=!1;let e=[],i,r=this.getPoint(0),o=0;e.push(0);for(let c=1;c<=t;c++)i=this.getPoint(c/t),o+=i.distanceTo(r),e.push(o),r=i;return this.cacheArcLengths=e,e}updateArcLengths(){this.needsUpdate=!0,this.getLengths()}getUtoTmapping(t,e){let i=this.getLengths(),r=0,o=i.length,c;e?c=e:c=t*i[o-1];let l=0,u=o-1,f;for(;l<=u;)if(r=Math.floor(l+(u-l)/2),f=i[r]-c,f<0)l=r+1;else if(f>0)u=r-1;else{u=r;break}if(r=u,i[r]===c)return r/(o-1);let p=i[r],_=i[r+1]-p,v=(c-p)/_;return(r+v)/(o-1)}getTangent(t,e){let r=t-1e-4,o=t+1e-4;r<0&&(r=0),o>1&&(o=1);let c=this.getPoint(r),l=this.getPoint(o),u=e||(c.isVector2?new bt:new Y);return u.copy(l).sub(c).normalize(),u}getTangentAt(t,e){let i=this.getUtoTmapping(t);return this.getTangent(i,e)}computeFrenetFrames(t,e){let i=new Y,r=[],o=[],c=[],l=new Y,u=new ve;for(let v=0;v<=t;v++){let M=v/t;r[v]=this.getTangentAt(M,new Y)}o[0]=new Y,c[0]=new Y;let f=Number.MAX_VALUE,p=Math.abs(r[0].x),m=Math.abs(r[0].y),_=Math.abs(r[0].z);p<=f&&(f=p,i.set(1,0,0)),m<=f&&(f=m,i.set(0,1,0)),_<=f&&i.set(0,0,1),l.crossVectors(r[0],i).normalize(),o[0].crossVectors(r[0],l),c[0].crossVectors(r[0],o[0]);for(let v=1;v<=t;v++){if(o[v]=o[v-1].clone(),c[v]=c[v-1].clone(),l.crossVectors(r[v-1],r[v]),l.length()>Number.EPSILON){l.normalize();let M=Math.acos(ze(r[v-1].dot(r[v]),-1,1));o[v].applyMatrix4(u.makeRotationAxis(l,M))}c[v].crossVectors(r[v],o[v])}if(e===!0){let v=Math.acos(ze(o[0].dot(o[t]),-1,1));v/=t,r[0].dot(l.crossVectors(o[0],o[t]))>0&&(v=-v);for(let M=1;M<=t;M++)o[M].applyMatrix4(u.makeRotationAxis(r[M],v*M)),c[M].crossVectors(r[M],o[M])}return{tangents:r,normals:o,binormals:c}}clone(){return new this.constructor().copy(this)}copy(t){return this.arcLengthDivisions=t.arcLengthDivisions,this}toJSON(){let t={metadata:{version:4.6,type:"Curve",generator:"Curve.toJSON"}};return t.arcLengthDivisions=this.arcLengthDivisions,t.type=this.type,t}fromJSON(t){return this.arcLengthDivisions=t.arcLengthDivisions,this}},Vs=class extends dn{constructor(t=0,e=0,i=1,r=1,o=0,c=Math.PI*2,l=!1,u=0){super(),this.isEllipseCurve=!0,this.type="EllipseCurve",this.aX=t,this.aY=e,this.xRadius=i,this.yRadius=r,this.aStartAngle=o,this.aEndAngle=c,this.aClockwise=l,this.aRotation=u}getPoint(t,e){let i=e||new bt,r=Math.PI*2,o=this.aEndAngle-this.aStartAngle,c=Math.abs(o)<Number.EPSILON;for(;o<0;)o+=r;for(;o>r;)o-=r;o<Number.EPSILON&&(c?o=0:o=r),this.aClockwise===!0&&!c&&(o===r?o=-r:o=o-r);let l=this.aStartAngle+t*o,u=this.aX+this.xRadius*Math.cos(l),f=this.aY+this.yRadius*Math.sin(l);if(this.aRotation!==0){let p=Math.cos(this.aRotation),m=Math.sin(this.aRotation),_=u-this.aX,v=f-this.aY;u=_*p-v*m+this.aX,f=_*m+v*p+this.aY}return i.set(u,f)}copy(t){return super.copy(t),this.aX=t.aX,this.aY=t.aY,this.xRadius=t.xRadius,this.yRadius=t.yRadius,this.aStartAngle=t.aStartAngle,this.aEndAngle=t.aEndAngle,this.aClockwise=t.aClockwise,this.aRotation=t.aRotation,this}toJSON(){let t=super.toJSON();return t.aX=this.aX,t.aY=this.aY,t.xRadius=this.xRadius,t.yRadius=this.yRadius,t.aStartAngle=this.aStartAngle,t.aEndAngle=this.aEndAngle,t.aClockwise=this.aClockwise,t.aRotation=this.aRotation,t}fromJSON(t){return super.fromJSON(t),this.aX=t.aX,this.aY=t.aY,this.xRadius=t.xRadius,this.yRadius=t.yRadius,this.aStartAngle=t.aStartAngle,this.aEndAngle=t.aEndAngle,this.aClockwise=t.aClockwise,this.aRotation=t.aRotation,this}},La=class extends Vs{constructor(t,e,i,r,o,c){super(t,e,i,i,r,o,c),this.isArcCurve=!0,this.type="ArcCurve"}};function sl(){let n=0,t=0,e=0,i=0;function r(o,c,l,u){n=o,t=l,e=-3*o+3*c-2*l-u,i=2*o-2*c+l+u}return{initCatmullRom:function(o,c,l,u,f){r(c,l,f*(l-o),f*(u-c))},initNonuniformCatmullRom:function(o,c,l,u,f,p,m){let _=(c-o)/f-(l-o)/(f+p)+(l-c)/p,v=(l-c)/p-(u-c)/(p+m)+(u-l)/m;_*=p,v*=p,r(c,l,_,v)},calc:function(o){let c=o*o,l=c*o;return n+t*o+e*c+i*l}}}var wr=new Y,ia=new sl,sa=new sl,ra=new sl,Da=class extends dn{constructor(t=[],e=!1,i="centripetal",r=.5){super(),this.isCatmullRomCurve3=!0,this.type="CatmullRomCurve3",this.points=t,this.closed=e,this.curveType=i,this.tension=r}getPoint(t,e=new Y){let i=e,r=this.points,o=r.length,c=(o-(this.closed?0:1))*t,l=Math.floor(c),u=c-l;this.closed?l+=l>0?0:(Math.floor(Math.abs(l)/o)+1)*o:u===0&&l===o-1&&(l=o-2,u=1);let f,p;this.closed||l>0?f=r[(l-1)%o]:(wr.subVectors(r[0],r[1]).add(r[0]),f=wr);let m=r[l%o],_=r[(l+1)%o];if(this.closed||l+2<o?p=r[(l+2)%o]:(wr.subVectors(r[o-1],r[o-2]).add(r[o-1]),p=wr),this.curveType==="centripetal"||this.curveType==="chordal"){let v=this.curveType==="chordal"?.5:.25,M=Math.pow(f.distanceToSquared(m),v),T=Math.pow(m.distanceToSquared(_),v),y=Math.pow(_.distanceToSquared(p),v);T<1e-4&&(T=1),M<1e-4&&(M=T),y<1e-4&&(y=T),ia.initNonuniformCatmullRom(f.x,m.x,_.x,p.x,M,T,y),sa.initNonuniformCatmullRom(f.y,m.y,_.y,p.y,M,T,y),ra.initNonuniformCatmullRom(f.z,m.z,_.z,p.z,M,T,y)}else this.curveType==="catmullrom"&&(ia.initCatmullRom(f.x,m.x,_.x,p.x,this.tension),sa.initCatmullRom(f.y,m.y,_.y,p.y,this.tension),ra.initCatmullRom(f.z,m.z,_.z,p.z,this.tension));return i.set(ia.calc(u),sa.calc(u),ra.calc(u)),i}copy(t){super.copy(t),this.points=[];for(let e=0,i=t.points.length;e<i;e++){let r=t.points[e];this.points.push(r.clone())}return this.closed=t.closed,this.curveType=t.curveType,this.tension=t.tension,this}toJSON(){let t=super.toJSON();t.points=[];for(let e=0,i=this.points.length;e<i;e++){let r=this.points[e];t.points.push(r.toArray())}return t.closed=this.closed,t.curveType=this.curveType,t.tension=this.tension,t}fromJSON(t){super.fromJSON(t),this.points=[];for(let e=0,i=t.points.length;e<i;e++){let r=t.points[e];this.points.push(new Y().fromArray(r))}return this.closed=t.closed,this.curveType=t.curveType,this.tension=t.tension,this}};function Jc(n,t,e,i,r){let o=(i-t)*.5,c=(r-e)*.5,l=n*n,u=n*l;return(2*e-2*i+o+c)*u+(-3*e+3*i-2*o-c)*l+o*n+e}function M0(n,t){let e=1-n;return e*e*t}function S0(n,t){return 2*(1-n)*n*t}function b0(n,t){return n*n*t}function Ls(n,t,e,i){return M0(n,t)+S0(n,e)+b0(n,i)}function T0(n,t){let e=1-n;return e*e*e*t}function E0(n,t){let e=1-n;return 3*e*e*n*t}function w0(n,t){return 3*(1-n)*n*n*t}function A0(n,t){return n*n*n*t}function Ds(n,t,e,i,r){return T0(n,t)+E0(n,e)+w0(n,i)+A0(n,r)}var io=class extends dn{constructor(t=new bt,e=new bt,i=new bt,r=new bt){super(),this.isCubicBezierCurve=!0,this.type="CubicBezierCurve",this.v0=t,this.v1=e,this.v2=i,this.v3=r}getPoint(t,e=new bt){let i=e,r=this.v0,o=this.v1,c=this.v2,l=this.v3;return i.set(Ds(t,r.x,o.x,c.x,l.x),Ds(t,r.y,o.y,c.y,l.y)),i}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this.v3.copy(t.v3),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t.v3=this.v3.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this.v3.fromArray(t.v3),this}},Na=class extends dn{constructor(t=new Y,e=new Y,i=new Y,r=new Y){super(),this.isCubicBezierCurve3=!0,this.type="CubicBezierCurve3",this.v0=t,this.v1=e,this.v2=i,this.v3=r}getPoint(t,e=new Y){let i=e,r=this.v0,o=this.v1,c=this.v2,l=this.v3;return i.set(Ds(t,r.x,o.x,c.x,l.x),Ds(t,r.y,o.y,c.y,l.y),Ds(t,r.z,o.z,c.z,l.z)),i}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this.v3.copy(t.v3),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t.v3=this.v3.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this.v3.fromArray(t.v3),this}},so=class extends dn{constructor(t=new bt,e=new bt){super(),this.isLineCurve=!0,this.type="LineCurve",this.v1=t,this.v2=e}getPoint(t,e=new bt){let i=e;return t===1?i.copy(this.v2):(i.copy(this.v2).sub(this.v1),i.multiplyScalar(t).add(this.v1)),i}getPointAt(t,e){return this.getPoint(t,e)}getTangent(t,e=new bt){return e.subVectors(this.v2,this.v1).normalize()}getTangentAt(t,e){return this.getTangent(t,e)}copy(t){return super.copy(t),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Oa=class extends dn{constructor(t=new Y,e=new Y){super(),this.isLineCurve3=!0,this.type="LineCurve3",this.v1=t,this.v2=e}getPoint(t,e=new Y){let i=e;return t===1?i.copy(this.v2):(i.copy(this.v2).sub(this.v1),i.multiplyScalar(t).add(this.v1)),i}getPointAt(t,e){return this.getPoint(t,e)}getTangent(t,e=new Y){return e.subVectors(this.v2,this.v1).normalize()}getTangentAt(t,e){return this.getTangent(t,e)}copy(t){return super.copy(t),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},ro=class extends dn{constructor(t=new bt,e=new bt,i=new bt){super(),this.isQuadraticBezierCurve=!0,this.type="QuadraticBezierCurve",this.v0=t,this.v1=e,this.v2=i}getPoint(t,e=new bt){let i=e,r=this.v0,o=this.v1,c=this.v2;return i.set(Ls(t,r.x,o.x,c.x),Ls(t,r.y,o.y,c.y)),i}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Ua=class extends dn{constructor(t=new Y,e=new Y,i=new Y){super(),this.isQuadraticBezierCurve3=!0,this.type="QuadraticBezierCurve3",this.v0=t,this.v1=e,this.v2=i}getPoint(t,e=new Y){let i=e,r=this.v0,o=this.v1,c=this.v2;return i.set(Ls(t,r.x,o.x,c.x),Ls(t,r.y,o.y,c.y),Ls(t,r.z,o.z,c.z)),i}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},oo=class extends dn{constructor(t=[]){super(),this.isSplineCurve=!0,this.type="SplineCurve",this.points=t}getPoint(t,e=new bt){let i=e,r=this.points,o=(r.length-1)*t,c=Math.floor(o),l=o-c,u=r[c===0?c:c-1],f=r[c],p=r[c>r.length-2?r.length-1:c+1],m=r[c>r.length-3?r.length-1:c+2];return i.set(Jc(l,u.x,f.x,p.x,m.x),Jc(l,u.y,f.y,p.y,m.y)),i}copy(t){super.copy(t),this.points=[];for(let e=0,i=t.points.length;e<i;e++){let r=t.points[e];this.points.push(r.clone())}return this}toJSON(){let t=super.toJSON();t.points=[];for(let e=0,i=this.points.length;e<i;e++){let r=this.points[e];t.points.push(r.toArray())}return t}fromJSON(t){super.fromJSON(t),this.points=[];for(let e=0,i=t.points.length;e<i;e++){let r=t.points[e];this.points.push(new bt().fromArray(r))}return this}},Fa=Object.freeze({__proto__:null,ArcCurve:La,CatmullRomCurve3:Da,CubicBezierCurve:io,CubicBezierCurve3:Na,EllipseCurve:Vs,LineCurve:so,LineCurve3:Oa,QuadraticBezierCurve:ro,QuadraticBezierCurve3:Ua,SplineCurve:oo}),Ba=class extends dn{constructor(){super(),this.type="CurvePath",this.curves=[],this.autoClose=!1}add(t){this.curves.push(t)}closePath(){let t=this.curves[0].getPoint(0),e=this.curves[this.curves.length-1].getPoint(1);if(!t.equals(e)){let i=t.isVector2===!0?"LineCurve":"LineCurve3";this.curves.push(new Fa[i](e,t))}return this}getPoint(t,e){let i=t*this.getLength(),r=this.getCurveLengths(),o=0;for(;o<r.length;){if(r[o]>=i){let c=r[o]-i,l=this.curves[o],u=l.getLength(),f=u===0?0:1-c/u;return l.getPointAt(f,e)}o++}return null}getLength(){let t=this.getCurveLengths();return t[t.length-1]}updateArcLengths(){this.needsUpdate=!0,this.cacheLengths=null,this.getCurveLengths()}getCurveLengths(){if(this.cacheLengths&&this.cacheLengths.length===this.curves.length)return this.cacheLengths;let t=[],e=0;for(let i=0,r=this.curves.length;i<r;i++)e+=this.curves[i].getLength(),t.push(e);return this.cacheLengths=t,t}getSpacedPoints(t=40){let e=[];for(let i=0;i<=t;i++)e.push(this.getPoint(i/t));return this.autoClose&&e.push(e[0]),e}getPoints(t=12){let e=[],i;for(let r=0,o=this.curves;r<o.length;r++){let c=o[r],l=c.isEllipseCurve?t*2:c.isLineCurve||c.isLineCurve3?1:c.isSplineCurve?t*c.points.length:t,u=c.getPoints(l);for(let f=0;f<u.length;f++){let p=u[f];i&&i.equals(p)||(e.push(p),i=p)}}return this.autoClose&&e.length>1&&!e[e.length-1].equals(e[0])&&e.push(e[0]),e}copy(t){super.copy(t),this.curves=[];for(let e=0,i=t.curves.length;e<i;e++){let r=t.curves[e];this.curves.push(r.clone())}return this.autoClose=t.autoClose,this}toJSON(){let t=super.toJSON();t.autoClose=this.autoClose,t.curves=[];for(let e=0,i=this.curves.length;e<i;e++){let r=this.curves[e];t.curves.push(r.toJSON())}return t}fromJSON(t){super.fromJSON(t),this.autoClose=t.autoClose,this.curves=[];for(let e=0,i=t.curves.length;e<i;e++){let r=t.curves[e];this.curves.push(new Fa[r.type]().fromJSON(r))}return this}},Si=class extends Ba{constructor(t){super(),this.type="Path",this.currentPoint=new bt,t&&this.setFromPoints(t)}setFromPoints(t){this.moveTo(t[0].x,t[0].y);for(let e=1,i=t.length;e<i;e++)this.lineTo(t[e].x,t[e].y);return this}moveTo(t,e){return this.currentPoint.set(t,e),this}lineTo(t,e){let i=new so(this.currentPoint.clone(),new bt(t,e));return this.curves.push(i),this.currentPoint.set(t,e),this}quadraticCurveTo(t,e,i,r){let o=new ro(this.currentPoint.clone(),new bt(t,e),new bt(i,r));return this.curves.push(o),this.currentPoint.set(i,r),this}bezierCurveTo(t,e,i,r,o,c){let l=new io(this.currentPoint.clone(),new bt(t,e),new bt(i,r),new bt(o,c));return this.curves.push(l),this.currentPoint.set(o,c),this}splineThru(t){let e=[this.currentPoint.clone()].concat(t),i=new oo(e);return this.curves.push(i),this.currentPoint.copy(t[t.length-1]),this}arc(t,e,i,r,o,c){let l=this.currentPoint.x,u=this.currentPoint.y;return this.absarc(t+l,e+u,i,r,o,c),this}absarc(t,e,i,r,o,c){return this.absellipse(t,e,i,i,r,o,c),this}ellipse(t,e,i,r,o,c,l,u){let f=this.currentPoint.x,p=this.currentPoint.y;return this.absellipse(t+f,e+p,i,r,o,c,l,u),this}absellipse(t,e,i,r,o,c,l,u){let f=new Vs(t,e,i,r,o,c,l,u);if(this.curves.length>0){let m=f.getPoint(0);m.equals(this.currentPoint)||this.lineTo(m.x,m.y)}this.curves.push(f);let p=f.getPoint(1);return this.currentPoint.copy(p),this}copy(t){return super.copy(t),this.currentPoint.copy(t.currentPoint),this}toJSON(){let t=super.toJSON();return t.currentPoint=this.currentPoint.toArray(),t}fromJSON(t){return super.fromJSON(t),this.currentPoint.fromArray(t.currentPoint),this}};var ao=class n extends Ie{constructor(t=1,e=1,i=1,r=32,o=1,c=!1,l=0,u=Math.PI*2){super(),this.type="CylinderGeometry",this.parameters={radiusTop:t,radiusBottom:e,height:i,radialSegments:r,heightSegments:o,openEnded:c,thetaStart:l,thetaLength:u};let f=this;r=Math.floor(r),o=Math.floor(o);let p=[],m=[],_=[],v=[],M=0,T=[],y=i/2,x=0;L(),c===!1&&(t>0&&S(!0),e>0&&S(!1)),this.setIndex(p),this.setAttribute("position",new Ne(m,3)),this.setAttribute("normal",new Ne(_,3)),this.setAttribute("uv",new Ne(v,2));function L(){let I=new Y,H=new Y,F=0,B=(e-t)/i;for(let et=0;et<=o;et++){let ft=[],E=et/o,w=E*(e-t)+t;for(let J=0;J<=r;J++){let j=J/r,U=j*u+l,O=Math.sin(U),q=Math.cos(U);H.x=w*O,H.y=-E*i+y,H.z=w*q,m.push(H.x,H.y,H.z),I.set(O,B,q).normalize(),_.push(I.x,I.y,I.z),v.push(j,1-E),ft.push(M++)}T.push(ft)}for(let et=0;et<r;et++)for(let ft=0;ft<o;ft++){let E=T[ft][et],w=T[ft+1][et],J=T[ft+1][et+1],j=T[ft][et+1];p.push(E,w,j),p.push(w,J,j),F+=6}f.addGroup(x,F,0),x+=F}function S(I){let H=M,F=new bt,B=new Y,et=0,ft=I===!0?t:e,E=I===!0?1:-1;for(let J=1;J<=r;J++)m.push(0,y*E,0),_.push(0,E,0),v.push(.5,.5),M++;let w=M;for(let J=0;J<=r;J++){let U=J/r*u+l,O=Math.cos(U),q=Math.sin(U);B.x=ft*q,B.y=y*E,B.z=ft*O,m.push(B.x,B.y,B.z),_.push(0,E,0),F.x=O*.5+.5,F.y=q*.5*E+.5,v.push(F.x,F.y),M++}for(let J=0;J<r;J++){let j=H+J,U=w+J;I===!0?p.push(U,U+1,j):p.push(U+1,U,j),et+=3}f.addGroup(x,et,I===!0?1:2),x+=et}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new n(t.radiusTop,t.radiusBottom,t.height,t.radialSegments,t.heightSegments,t.openEnded,t.thetaStart,t.thetaLength)}};var Ar=new Y,Pr=new Y,oa=new Y,Cr=new gi,lo=class extends Ie{constructor(t=null,e=1){if(super(),this.type="EdgesGeometry",this.parameters={geometry:t,thresholdAngle:e},t!==null){let r=Math.pow(10,4),o=Math.cos(ns*e),c=t.getIndex(),l=t.getAttribute("position"),u=c?c.count:l.count,f=[0,0,0],p=["a","b","c"],m=new Array(3),_={},v=[];for(let M=0;M<u;M+=3){c?(f[0]=c.getX(M),f[1]=c.getX(M+1),f[2]=c.getX(M+2)):(f[0]=M,f[1]=M+1,f[2]=M+2);let{a:T,b:y,c:x}=Cr;if(T.fromBufferAttribute(l,f[0]),y.fromBufferAttribute(l,f[1]),x.fromBufferAttribute(l,f[2]),Cr.getNormal(oa),m[0]=`${Math.round(T.x*r)},${Math.round(T.y*r)},${Math.round(T.z*r)}`,m[1]=`${Math.round(y.x*r)},${Math.round(y.y*r)},${Math.round(y.z*r)}`,m[2]=`${Math.round(x.x*r)},${Math.round(x.y*r)},${Math.round(x.z*r)}`,!(m[0]===m[1]||m[1]===m[2]||m[2]===m[0]))for(let L=0;L<3;L++){let S=(L+1)%3,I=m[L],H=m[S],F=Cr[p[L]],B=Cr[p[S]],et=`${I}_${H}`,ft=`${H}_${I}`;ft in _&&_[ft]?(oa.dot(_[ft].normal)<=o&&(v.push(F.x,F.y,F.z),v.push(B.x,B.y,B.z)),_[ft]=null):et in _||(_[et]={index0:f[L],index1:f[S],normal:oa.clone()})}}for(let M in _)if(_[M]){let{index0:T,index1:y}=_[M];Ar.fromBufferAttribute(l,T),Pr.fromBufferAttribute(l,y),v.push(Ar.x,Ar.y,Ar.z),v.push(Pr.x,Pr.y,Pr.z)}this.setAttribute("position",new Ne(v,3))}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}},bi=class extends Si{constructor(t){super(t),this.uuid=Ci(),this.type="Shape",this.holes=[]}getPointsHoles(t){let e=[];for(let i=0,r=this.holes.length;i<r;i++)e[i]=this.holes[i].getPoints(t);return e}extractPoints(t){return{shape:this.getPoints(t),holes:this.getPointsHoles(t)}}copy(t){super.copy(t),this.holes=[];for(let e=0,i=t.holes.length;e<i;e++){let r=t.holes[e];this.holes.push(r.clone())}return this}toJSON(){let t=super.toJSON();t.uuid=this.uuid,t.holes=[];for(let e=0,i=this.holes.length;e<i;e++){let r=this.holes[e];t.holes.push(r.toJSON())}return t}fromJSON(t){super.fromJSON(t),this.uuid=t.uuid,this.holes=[];for(let e=0,i=t.holes.length;e<i;e++){let r=t.holes[e];this.holes.push(new Si().fromJSON(r))}return this}},P0={triangulate:function(n,t,e=2){let i=t&&t.length,r=i?t[0]*e:n.length,o=wh(n,0,r,e,!0),c=[];if(!o||o.next===o.prev)return c;let l,u,f,p,m,_,v;if(i&&(o=D0(n,t,o,e)),n.length>80*e){l=f=n[0],u=p=n[1];for(let M=e;M<r;M+=e)m=n[M],_=n[M+1],m<l&&(l=m),_<u&&(u=_),m>f&&(f=m),_>p&&(p=_);v=Math.max(f-l,p-u),v=v!==0?32767/v:0}return Hs(o,c,e,l,u,v,0),c}};function wh(n,t,e,i,r){let o,c;if(r===X0(n,t,e,i)>0)for(o=t;o<e;o+=i)c=Kc(o,n[o],n[o+1],c);else for(o=e-i;o>=t;o-=i)c=Kc(o,n[o],n[o+1],c);return c&&mo(c,c.next)&&(Xs(c),c=c.next),c}function Ti(n,t){if(!n)return n;t||(t=n);let e=n,i;do if(i=!1,!e.steiner&&(mo(e,e.next)||Ee(e.prev,e,e.next)===0)){if(Xs(e),e=t=e.prev,e===e.next)break;i=!0}else e=e.next;while(i||e!==t);return t}function Hs(n,t,e,i,r,o,c){if(!n)return;!c&&o&&B0(n,i,r,o);let l=n,u,f;for(;n.prev!==n.next;){if(u=n.prev,f=n.next,o?I0(n,i,r,o):C0(n)){t.push(u.i/e|0),t.push(n.i/e|0),t.push(f.i/e|0),Xs(n),n=f.next,l=f.next;continue}if(n=f,n===l){c?c===1?(n=R0(Ti(n),t,e),Hs(n,t,e,i,r,o,2)):c===2&&L0(n,t,e,i,r,o):Hs(Ti(n),t,e,i,r,o,1);break}}}function C0(n){let t=n.prev,e=n,i=n.next;if(Ee(t,e,i)>=0)return!1;let r=t.x,o=e.x,c=i.x,l=t.y,u=e.y,f=i.y,p=r<o?r<c?r:c:o<c?o:c,m=l<u?l<f?l:f:u<f?u:f,_=r>o?r>c?r:c:o>c?o:c,v=l>u?l>f?l:f:u>f?u:f,M=i.next;for(;M!==t;){if(M.x>=p&&M.x<=_&&M.y>=m&&M.y<=v&&ts(r,l,o,u,c,f,M.x,M.y)&&Ee(M.prev,M,M.next)>=0)return!1;M=M.next}return!0}function I0(n,t,e,i){let r=n.prev,o=n,c=n.next;if(Ee(r,o,c)>=0)return!1;let l=r.x,u=o.x,f=c.x,p=r.y,m=o.y,_=c.y,v=l<u?l<f?l:f:u<f?u:f,M=p<m?p<_?p:_:m<_?m:_,T=l>u?l>f?l:f:u>f?u:f,y=p>m?p>_?p:_:m>_?m:_,x=za(v,M,t,e,i),L=za(T,y,t,e,i),S=n.prevZ,I=n.nextZ;for(;S&&S.z>=x&&I&&I.z<=L;){if(S.x>=v&&S.x<=T&&S.y>=M&&S.y<=y&&S!==r&&S!==c&&ts(l,p,u,m,f,_,S.x,S.y)&&Ee(S.prev,S,S.next)>=0||(S=S.prevZ,I.x>=v&&I.x<=T&&I.y>=M&&I.y<=y&&I!==r&&I!==c&&ts(l,p,u,m,f,_,I.x,I.y)&&Ee(I.prev,I,I.next)>=0))return!1;I=I.nextZ}for(;S&&S.z>=x;){if(S.x>=v&&S.x<=T&&S.y>=M&&S.y<=y&&S!==r&&S!==c&&ts(l,p,u,m,f,_,S.x,S.y)&&Ee(S.prev,S,S.next)>=0)return!1;S=S.prevZ}for(;I&&I.z<=L;){if(I.x>=v&&I.x<=T&&I.y>=M&&I.y<=y&&I!==r&&I!==c&&ts(l,p,u,m,f,_,I.x,I.y)&&Ee(I.prev,I,I.next)>=0)return!1;I=I.nextZ}return!0}function R0(n,t,e){let i=n;do{let r=i.prev,o=i.next.next;!mo(r,o)&&Ah(r,i,i.next,o)&&Gs(r,o)&&Gs(o,r)&&(t.push(r.i/e|0),t.push(i.i/e|0),t.push(o.i/e|0),Xs(i),Xs(i.next),i=n=o),i=i.next}while(i!==n);return Ti(i)}function L0(n,t,e,i,r,o){let c=n;do{let l=c.next.next;for(;l!==c.prev;){if(c.i!==l.i&&V0(c,l)){let u=Ph(c,l);c=Ti(c,c.next),u=Ti(u,u.next),Hs(c,t,e,i,r,o,0),Hs(u,t,e,i,r,o,0);return}l=l.next}c=c.next}while(c!==n)}function D0(n,t,e,i){let r=[],o,c,l,u,f;for(o=0,c=t.length;o<c;o++)l=t[o]*i,u=o<c-1?t[o+1]*i:n.length,f=wh(n,l,u,i,!1),f===f.next&&(f.steiner=!0),r.push(k0(f));for(r.sort(N0),o=0;o<r.length;o++)e=O0(r[o],e);return e}function N0(n,t){return n.x-t.x}function O0(n,t){let e=U0(n,t);if(!e)return t;let i=Ph(e,n);return Ti(i,i.next),Ti(e,e.next)}function U0(n,t){let e=t,i=-1/0,r,o=n.x,c=n.y;do{if(c<=e.y&&c>=e.next.y&&e.next.y!==e.y){let _=e.x+(c-e.y)*(e.next.x-e.x)/(e.next.y-e.y);if(_<=o&&_>i&&(i=_,r=e.x<e.next.x?e:e.next,_===o))return r}e=e.next}while(e!==t);if(!r)return null;let l=r,u=r.x,f=r.y,p=1/0,m;e=r;do o>=e.x&&e.x>=u&&o!==e.x&&ts(c<f?o:i,c,u,f,c<f?i:o,c,e.x,e.y)&&(m=Math.abs(c-e.y)/(o-e.x),Gs(e,n)&&(m<p||m===p&&(e.x>r.x||e.x===r.x&&F0(r,e)))&&(r=e,p=m)),e=e.next;while(e!==l);return r}function F0(n,t){return Ee(n.prev,n,t.prev)<0&&Ee(t.next,n,n.next)<0}function B0(n,t,e,i){let r=n;do r.z===0&&(r.z=za(r.x,r.y,t,e,i)),r.prevZ=r.prev,r.nextZ=r.next,r=r.next;while(r!==n);r.prevZ.nextZ=null,r.prevZ=null,z0(r)}function z0(n){let t,e,i,r,o,c,l,u,f=1;do{for(e=n,n=null,o=null,c=0;e;){for(c++,i=e,l=0,t=0;t<f&&(l++,i=i.nextZ,!!i);t++);for(u=f;l>0||u>0&&i;)l!==0&&(u===0||!i||e.z<=i.z)?(r=e,e=e.nextZ,l--):(r=i,i=i.nextZ,u--),o?o.nextZ=r:n=r,r.prevZ=o,o=r;e=i}o.nextZ=null,f*=2}while(c>1);return n}function za(n,t,e,i,r){return n=(n-e)*r|0,t=(t-i)*r|0,n=(n|n<<8)&16711935,n=(n|n<<4)&252645135,n=(n|n<<2)&858993459,n=(n|n<<1)&1431655765,t=(t|t<<8)&16711935,t=(t|t<<4)&252645135,t=(t|t<<2)&858993459,t=(t|t<<1)&1431655765,n|t<<1}function k0(n){let t=n,e=n;do(t.x<e.x||t.x===e.x&&t.y<e.y)&&(e=t),t=t.next;while(t!==n);return e}function ts(n,t,e,i,r,o,c,l){return(r-c)*(t-l)>=(n-c)*(o-l)&&(n-c)*(i-l)>=(e-c)*(t-l)&&(e-c)*(o-l)>=(r-c)*(i-l)}function V0(n,t){return n.next.i!==t.i&&n.prev.i!==t.i&&!H0(n,t)&&(Gs(n,t)&&Gs(t,n)&&G0(n,t)&&(Ee(n.prev,n,t.prev)||Ee(n,t.prev,t))||mo(n,t)&&Ee(n.prev,n,n.next)>0&&Ee(t.prev,t,t.next)>0)}function Ee(n,t,e){return(t.y-n.y)*(e.x-t.x)-(t.x-n.x)*(e.y-t.y)}function mo(n,t){return n.x===t.x&&n.y===t.y}function Ah(n,t,e,i){let r=Rr(Ee(n,t,e)),o=Rr(Ee(n,t,i)),c=Rr(Ee(e,i,n)),l=Rr(Ee(e,i,t));return!!(r!==o&&c!==l||r===0&&Ir(n,e,t)||o===0&&Ir(n,i,t)||c===0&&Ir(e,n,i)||l===0&&Ir(e,t,i))}function Ir(n,t,e){return t.x<=Math.max(n.x,e.x)&&t.x>=Math.min(n.x,e.x)&&t.y<=Math.max(n.y,e.y)&&t.y>=Math.min(n.y,e.y)}function Rr(n){return n>0?1:n<0?-1:0}function H0(n,t){let e=n;do{if(e.i!==n.i&&e.next.i!==n.i&&e.i!==t.i&&e.next.i!==t.i&&Ah(e,e.next,n,t))return!0;e=e.next}while(e!==n);return!1}function Gs(n,t){return Ee(n.prev,n,n.next)<0?Ee(n,t,n.next)>=0&&Ee(n,n.prev,t)>=0:Ee(n,t,n.prev)<0||Ee(n,n.next,t)<0}function G0(n,t){let e=n,i=!1,r=(n.x+t.x)/2,o=(n.y+t.y)/2;do e.y>o!=e.next.y>o&&e.next.y!==e.y&&r<(e.next.x-e.x)*(o-e.y)/(e.next.y-e.y)+e.x&&(i=!i),e=e.next;while(e!==n);return i}function Ph(n,t){let e=new ka(n.i,n.x,n.y),i=new ka(t.i,t.x,t.y),r=n.next,o=t.prev;return n.next=t,t.prev=n,e.next=r,r.prev=e,i.next=e,e.prev=i,o.next=i,i.prev=o,i}function Kc(n,t,e,i){let r=new ka(n,t,e);return i?(r.next=i.next,r.prev=i,i.next.prev=r,i.next=r):(r.prev=r,r.next=r),r}function Xs(n){n.next.prev=n.prev,n.prev.next=n.next,n.prevZ&&(n.prevZ.nextZ=n.nextZ),n.nextZ&&(n.nextZ.prevZ=n.prevZ)}function ka(n,t,e){this.i=n,this.x=t,this.y=e,this.prev=null,this.next=null,this.z=0,this.prevZ=null,this.nextZ=null,this.steiner=!1}function X0(n,t,e,i){let r=0;for(let o=t,c=e-i;o<e;o+=i)r+=(n[c]-n[o])*(n[o+1]+n[c+1]),c=o;return r}var Ns=class n{static area(t){let e=t.length,i=0;for(let r=e-1,o=0;o<e;r=o++)i+=t[r].x*t[o].y-t[o].x*t[r].y;return i*.5}static isClockWise(t){return n.area(t)<0}static triangulateShape(t,e){let i=[],r=[],o=[];$c(t),jc(i,t);let c=t.length;e.forEach($c);for(let u=0;u<e.length;u++)r.push(c),c+=e[u].length,jc(i,e[u]);let l=P0.triangulate(i,r);for(let u=0;u<l.length;u+=3)o.push(l.slice(u,u+3));return o}};function $c(n){let t=n.length;t>2&&n[t-1].equals(n[0])&&n.pop()}function jc(n,t){for(let e=0;e<t.length;e++)n.push(t[e].x),n.push(t[e].y)}var fs=class n extends Ie{constructor(t=new bi([new bt(.5,.5),new bt(-.5,.5),new bt(-.5,-.5),new bt(.5,-.5)]),e={}){super(),this.type="ExtrudeGeometry",this.parameters={shapes:t,options:e},t=Array.isArray(t)?t:[t];let i=this,r=[],o=[];for(let l=0,u=t.length;l<u;l++){let f=t[l];c(f)}this.setAttribute("position",new Ne(r,3)),this.setAttribute("uv",new Ne(o,2)),this.computeVertexNormals();function c(l){let u=[],f=e.curveSegments!==void 0?e.curveSegments:12,p=e.steps!==void 0?e.steps:1,m=e.depth!==void 0?e.depth:1,_=e.bevelEnabled!==void 0?e.bevelEnabled:!0,v=e.bevelThickness!==void 0?e.bevelThickness:.2,M=e.bevelSize!==void 0?e.bevelSize:v-.1,T=e.bevelOffset!==void 0?e.bevelOffset:0,y=e.bevelSegments!==void 0?e.bevelSegments:3,x=e.extrudePath,L=e.UVGenerator!==void 0?e.UVGenerator:W0,S,I=!1,H,F,B,et;x&&(S=x.getSpacedPoints(p),I=!0,_=!1,H=x.computeFrenetFrames(p,!1),F=new Y,B=new Y,et=new Y),_||(y=0,v=0,M=0,T=0);let ft=l.extractPoints(f),E=ft.shape,w=ft.holes;if(!Ns.isClockWise(E)){E=E.reverse();for(let k=0,St=w.length;k<St;k++){let ct=w[k];Ns.isClockWise(ct)&&(w[k]=ct.reverse())}}let j=Ns.triangulateShape(E,w),U=E;for(let k=0,St=w.length;k<St;k++){let ct=w[k];E=E.concat(ct)}function O(k,St,ct){return St||console.error("THREE.ExtrudeGeometry: vec does not exist"),k.clone().addScaledVector(St,ct)}let q=E.length,N=j.length;function P(k,St,ct){let vt,ht,zt,It=k.x-St.x,R=k.y-St.y,A=ct.x-k.x,Q=ct.y-k.y,st=It*It+R*R,at=It*Q-R*A;if(Math.abs(at)>Number.EPSILON){let ut=Math.sqrt(st),Lt=Math.sqrt(A*A+Q*Q),_t=St.x-R/ut,Ct=St.y+It/ut,Vt=ct.x-Q/Lt,qt=ct.y+A/Lt,gt=((Vt-_t)*Q-(qt-Ct)*A)/(It*Q-R*A);vt=_t+It*gt-k.x,ht=Ct+R*gt-k.y;let te=vt*vt+ht*ht;if(te<=2)return new bt(vt,ht);zt=Math.sqrt(te/2)}else{let ut=!1;It>Number.EPSILON?A>Number.EPSILON&&(ut=!0):It<-Number.EPSILON?A<-Number.EPSILON&&(ut=!0):Math.sign(R)===Math.sign(Q)&&(ut=!0),ut?(vt=-R,ht=It,zt=Math.sqrt(st)):(vt=It,ht=R,zt=Math.sqrt(st/2))}return new bt(vt/zt,ht/zt)}let W=[];for(let k=0,St=U.length,ct=St-1,vt=k+1;k<St;k++,ct++,vt++)ct===St&&(ct=0),vt===St&&(vt=0),W[k]=P(U[k],U[ct],U[vt]);let Z=[],K,$=W.concat();for(let k=0,St=w.length;k<St;k++){let ct=w[k];K=[];for(let vt=0,ht=ct.length,zt=ht-1,It=vt+1;vt<ht;vt++,zt++,It++)zt===ht&&(zt=0),It===ht&&(It=0),K[vt]=P(ct[vt],ct[zt],ct[It]);Z.push(K),$=$.concat(K)}for(let k=0;k<y;k++){let St=k/y,ct=v*Math.cos(St*Math.PI/2),vt=M*Math.sin(St*Math.PI/2)+T;for(let ht=0,zt=U.length;ht<zt;ht++){let It=O(U[ht],W[ht],vt);At(It.x,It.y,-ct)}for(let ht=0,zt=w.length;ht<zt;ht++){let It=w[ht];K=Z[ht];for(let R=0,A=It.length;R<A;R++){let Q=O(It[R],K[R],vt);At(Q.x,Q.y,-ct)}}}let Tt=M+T;for(let k=0;k<q;k++){let St=_?O(E[k],$[k],Tt):E[k];I?(B.copy(H.normals[0]).multiplyScalar(St.x),F.copy(H.binormals[0]).multiplyScalar(St.y),et.copy(S[0]).add(B).add(F),At(et.x,et.y,et.z)):At(St.x,St.y,0)}for(let k=1;k<=p;k++)for(let St=0;St<q;St++){let ct=_?O(E[St],$[St],Tt):E[St];I?(B.copy(H.normals[k]).multiplyScalar(ct.x),F.copy(H.binormals[k]).multiplyScalar(ct.y),et.copy(S[k]).add(B).add(F),At(et.x,et.y,et.z)):At(ct.x,ct.y,m/p*k)}for(let k=y-1;k>=0;k--){let St=k/y,ct=v*Math.cos(St*Math.PI/2),vt=M*Math.sin(St*Math.PI/2)+T;for(let ht=0,zt=U.length;ht<zt;ht++){let It=O(U[ht],W[ht],vt);At(It.x,It.y,m+ct)}for(let ht=0,zt=w.length;ht<zt;ht++){let It=w[ht];K=Z[ht];for(let R=0,A=It.length;R<A;R++){let Q=O(It[R],K[R],vt);I?At(Q.x,Q.y+S[p-1].y,S[p-1].x+ct):At(Q.x,Q.y,m+ct)}}}nt(),dt();function nt(){let k=r.length/3;if(_){let St=0,ct=q*St;for(let vt=0;vt<N;vt++){let ht=j[vt];Pt(ht[2]+ct,ht[1]+ct,ht[0]+ct)}St=p+y*2,ct=q*St;for(let vt=0;vt<N;vt++){let ht=j[vt];Pt(ht[0]+ct,ht[1]+ct,ht[2]+ct)}}else{for(let St=0;St<N;St++){let ct=j[St];Pt(ct[2],ct[1],ct[0])}for(let St=0;St<N;St++){let ct=j[St];Pt(ct[0]+q*p,ct[1]+q*p,ct[2]+q*p)}}i.addGroup(k,r.length/3-k,0)}function dt(){let k=r.length/3,St=0;mt(U,St),St+=U.length;for(let ct=0,vt=w.length;ct<vt;ct++){let ht=w[ct];mt(ht,St),St+=ht.length}i.addGroup(k,r.length/3-k,1)}function mt(k,St){let ct=k.length;for(;--ct>=0;){let vt=ct,ht=ct-1;ht<0&&(ht=k.length-1);for(let zt=0,It=p+y*2;zt<It;zt++){let R=q*zt,A=q*(zt+1),Q=St+vt+R,st=St+ht+R,at=St+ht+A,ut=St+vt+A;wt(Q,st,at,ut)}}}function At(k,St,ct){u.push(k),u.push(St),u.push(ct)}function Pt(k,St,ct){kt(k),kt(St),kt(ct);let vt=r.length/3,ht=L.generateTopUV(i,r,vt-3,vt-2,vt-1);Ut(ht[0]),Ut(ht[1]),Ut(ht[2])}function wt(k,St,ct,vt){kt(k),kt(St),kt(vt),kt(St),kt(ct),kt(vt);let ht=r.length/3,zt=L.generateSideWallUV(i,r,ht-6,ht-3,ht-2,ht-1);Ut(zt[0]),Ut(zt[1]),Ut(zt[3]),Ut(zt[1]),Ut(zt[2]),Ut(zt[3])}function kt(k){r.push(u[k*3+0]),r.push(u[k*3+1]),r.push(u[k*3+2])}function Ut(k){o.push(k.x),o.push(k.y)}}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}toJSON(){let t=super.toJSON(),e=this.parameters.shapes,i=this.parameters.options;return Y0(e,i,t)}static fromJSON(t,e){let i=[];for(let o=0,c=t.shapes.length;o<c;o++){let l=e[t.shapes[o]];i.push(l)}let r=t.options.extrudePath;return r!==void 0&&(t.options.extrudePath=new Fa[r.type]().fromJSON(r)),new n(i,t.options)}},W0={generateTopUV:function(n,t,e,i,r){let o=t[e*3],c=t[e*3+1],l=t[i*3],u=t[i*3+1],f=t[r*3],p=t[r*3+1];return[new bt(o,c),new bt(l,u),new bt(f,p)]},generateSideWallUV:function(n,t,e,i,r,o){let c=t[e*3],l=t[e*3+1],u=t[e*3+2],f=t[i*3],p=t[i*3+1],m=t[i*3+2],_=t[r*3],v=t[r*3+1],M=t[r*3+2],T=t[o*3],y=t[o*3+1],x=t[o*3+2];return Math.abs(l-p)<Math.abs(c-f)?[new bt(c,1-u),new bt(f,1-m),new bt(_,1-M),new bt(T,1-x)]:[new bt(l,1-u),new bt(p,1-m),new bt(v,1-M),new bt(y,1-x)]}};function Y0(n,t,e){if(e.shapes=[],Array.isArray(n))for(let i=0,r=n.length;i<r;i++){let o=n[i];e.shapes.push(o.uuid)}else e.shapes.push(n.uuid);return e.options=Object.assign({},t),t.extrudePath!==void 0&&(e.options.extrudePath=t.extrudePath.toJSON()),e}var si=class extends ii{constructor(t){super(),this.isMeshStandardMaterial=!0,this.defines={STANDARD:""},this.type="MeshStandardMaterial",this.color=new ie(16777215),this.roughness=1,this.metalness=0,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new ie(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=dh,this.normalScale=new bt(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.roughnessMap=null,this.metalnessMap=null,this.alphaMap=null,this.envMap=null,this.envMapIntensity=1,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.flatShading=!1,this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.defines={STANDARD:""},this.color.copy(t.color),this.roughness=t.roughness,this.metalness=t.metalness,this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.emissive.copy(t.emissive),this.emissiveMap=t.emissiveMap,this.emissiveIntensity=t.emissiveIntensity,this.bumpMap=t.bumpMap,this.bumpScale=t.bumpScale,this.normalMap=t.normalMap,this.normalMapType=t.normalMapType,this.normalScale.copy(t.normalScale),this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.roughnessMap=t.roughnessMap,this.metalnessMap=t.metalnessMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.envMapIntensity=t.envMapIntensity,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.flatShading=t.flatShading,this.fog=t.fog,this}};function Lr(n,t,e){return!n||!e&&n.constructor===t?n:typeof t.BYTES_PER_ELEMENT=="number"?new t(n):Array.prototype.slice.call(n)}function q0(n){return ArrayBuffer.isView(n)&&!(n instanceof DataView)}var ds=class{constructor(t,e,i,r){this.parameterPositions=t,this._cachedIndex=0,this.resultBuffer=r!==void 0?r:new e.constructor(i),this.sampleValues=e,this.valueSize=i,this.settings=null,this.DefaultSettings_={}}evaluate(t){let e=this.parameterPositions,i=this._cachedIndex,r=e[i],o=e[i-1];n:{t:{let c;e:{i:if(!(t<r)){for(let l=i+2;;){if(r===void 0){if(t<o)break i;return i=e.length,this._cachedIndex=i,this.copySampleValue_(i-1)}if(i===l)break;if(o=r,r=e[++i],t<r)break t}c=e.length;break e}if(!(t>=o)){let l=e[1];t<l&&(i=2,o=l);for(let u=i-2;;){if(o===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(i===u)break;if(r=o,o=e[--i-1],t>=o)break t}c=i,i=0;break e}break n}for(;i<c;){let l=i+c>>>1;t<e[l]?c=l:i=l+1}if(r=e[i],o=e[i-1],o===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(r===void 0)return i=e.length,this._cachedIndex=i,this.copySampleValue_(i-1)}this._cachedIndex=i,this.intervalChanged_(i,o,r)}return this.interpolate_(i,o,t,r)}getSettings_(){return this.settings||this.DefaultSettings_}copySampleValue_(t){let e=this.resultBuffer,i=this.sampleValues,r=this.valueSize,o=t*r;for(let c=0;c!==r;++c)e[c]=i[o+c];return e}interpolate_(){throw new Error("call to abstract method")}intervalChanged_(){}},Va=class extends ds{constructor(t,e,i,r){super(t,e,i,r),this._weightPrev=-0,this._offsetPrev=-0,this._weightNext=-0,this._offsetNext=-0,this.DefaultSettings_={endingStart:jl,endingEnd:jl}}intervalChanged_(t,e,i){let r=this.parameterPositions,o=t-2,c=t+1,l=r[o],u=r[c];if(l===void 0)switch(this.getSettings_().endingStart){case Ql:o=t,l=2*e-i;break;case tc:o=r.length-2,l=e+r[o]-r[o+1];break;default:o=t,l=i}if(u===void 0)switch(this.getSettings_().endingEnd){case Ql:c=t,u=2*i-e;break;case tc:c=1,u=i+r[1]-r[0];break;default:c=t-1,u=e}let f=(i-e)*.5,p=this.valueSize;this._weightPrev=f/(e-l),this._weightNext=f/(u-i),this._offsetPrev=o*p,this._offsetNext=c*p}interpolate_(t,e,i,r){let o=this.resultBuffer,c=this.sampleValues,l=this.valueSize,u=t*l,f=u-l,p=this._offsetPrev,m=this._offsetNext,_=this._weightPrev,v=this._weightNext,M=(i-e)/(r-e),T=M*M,y=T*M,x=-_*y+2*_*T-_*M,L=(1+_)*y+(-1.5-2*_)*T+(-.5+_)*M+1,S=(-1-v)*y+(1.5+v)*T+.5*M,I=v*y-v*T;for(let H=0;H!==l;++H)o[H]=x*c[p+H]+L*c[f+H]+S*c[u+H]+I*c[m+H];return o}},Ha=class extends ds{constructor(t,e,i,r){super(t,e,i,r)}interpolate_(t,e,i,r){let o=this.resultBuffer,c=this.sampleValues,l=this.valueSize,u=t*l,f=u-l,p=(i-e)/(r-e),m=1-p;for(let _=0;_!==l;++_)o[_]=c[f+_]*m+c[u+_]*p;return o}},Ga=class extends ds{constructor(t,e,i,r){super(t,e,i,r)}interpolate_(t){return this.copySampleValue_(t-1)}},Sn=class{constructor(t,e,i,r){if(t===void 0)throw new Error("THREE.KeyframeTrack: track name is undefined");if(e===void 0||e.length===0)throw new Error("THREE.KeyframeTrack: no keyframes in track named "+t);this.name=t,this.times=Lr(e,this.TimeBufferType),this.values=Lr(i,this.ValueBufferType),this.setInterpolation(r||this.DefaultInterpolation)}static toJSON(t){let e=t.constructor,i;if(e.toJSON!==this.toJSON)i=e.toJSON(t);else{i={name:t.name,times:Lr(t.times,Array),values:Lr(t.values,Array)};let r=t.getInterpolation();r!==t.DefaultInterpolation&&(i.interpolation=r)}return i.type=t.ValueTypeName,i}InterpolantFactoryMethodDiscrete(t){return new Ga(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodLinear(t){return new Ha(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodSmooth(t){return new Va(this.times,this.values,this.getValueSize(),t)}setInterpolation(t){let e;switch(t){case Nr:e=this.InterpolantFactoryMethodDiscrete;break;case Or:e=this.InterpolantFactoryMethodLinear;break;case Do:e=this.InterpolantFactoryMethodSmooth;break}if(e===void 0){let i="unsupported interpolation for "+this.ValueTypeName+" keyframe track named "+this.name;if(this.createInterpolant===void 0)if(t!==this.DefaultInterpolation)this.setInterpolation(this.DefaultInterpolation);else throw new Error(i);return console.warn("THREE.KeyframeTrack:",i),this}return this.createInterpolant=e,this}getInterpolation(){switch(this.createInterpolant){case this.InterpolantFactoryMethodDiscrete:return Nr;case this.InterpolantFactoryMethodLinear:return Or;case this.InterpolantFactoryMethodSmooth:return Do}}getValueSize(){return this.values.length/this.times.length}shift(t){if(t!==0){let e=this.times;for(let i=0,r=e.length;i!==r;++i)e[i]+=t}return this}scale(t){if(t!==1){let e=this.times;for(let i=0,r=e.length;i!==r;++i)e[i]*=t}return this}trim(t,e){let i=this.times,r=i.length,o=0,c=r-1;for(;o!==r&&i[o]<t;)++o;for(;c!==-1&&i[c]>e;)--c;if(++c,o!==0||c!==r){o>=c&&(c=Math.max(c,1),o=c-1);let l=this.getValueSize();this.times=i.slice(o,c),this.values=this.values.slice(o*l,c*l)}return this}validate(){let t=!0,e=this.getValueSize();e-Math.floor(e)!==0&&(console.error("THREE.KeyframeTrack: Invalid value size in track.",this),t=!1);let i=this.times,r=this.values,o=i.length;o===0&&(console.error("THREE.KeyframeTrack: Track is empty.",this),t=!1);let c=null;for(let l=0;l!==o;l++){let u=i[l];if(typeof u=="number"&&isNaN(u)){console.error("THREE.KeyframeTrack: Time is not a valid number.",this,l,u),t=!1;break}if(c!==null&&c>u){console.error("THREE.KeyframeTrack: Out of order keys.",this,l,u,c),t=!1;break}c=u}if(r!==void 0&&q0(r))for(let l=0,u=r.length;l!==u;++l){let f=r[l];if(isNaN(f)){console.error("THREE.KeyframeTrack: Value is not a valid number.",this,l,f),t=!1;break}}return t}optimize(){let t=this.times.slice(),e=this.values.slice(),i=this.getValueSize(),r=this.getInterpolation()===Do,o=t.length-1,c=1;for(let l=1;l<o;++l){let u=!1,f=t[l],p=t[l+1];if(f!==p&&(l!==1||f!==t[0]))if(r)u=!0;else{let m=l*i,_=m-i,v=m+i;for(let M=0;M!==i;++M){let T=e[m+M];if(T!==e[_+M]||T!==e[v+M]){u=!0;break}}}if(u){if(l!==c){t[c]=t[l];let m=l*i,_=c*i;for(let v=0;v!==i;++v)e[_+v]=e[m+v]}++c}}if(o>0){t[c]=t[o];for(let l=o*i,u=c*i,f=0;f!==i;++f)e[u+f]=e[l+f];++c}return c!==t.length?(this.times=t.slice(0,c),this.values=e.slice(0,c*i)):(this.times=t,this.values=e),this}clone(){let t=this.times.slice(),e=this.values.slice(),i=this.constructor,r=new i(this.name,t,e);return r.createInterpolant=this.createInterpolant,r}};Sn.prototype.TimeBufferType=Float32Array;Sn.prototype.ValueBufferType=Float32Array;Sn.prototype.DefaultInterpolation=Or;var Ei=class extends Sn{};Ei.prototype.ValueTypeName="bool";Ei.prototype.ValueBufferType=Array;Ei.prototype.DefaultInterpolation=Nr;Ei.prototype.InterpolantFactoryMethodLinear=void 0;Ei.prototype.InterpolantFactoryMethodSmooth=void 0;var Xa=class extends Sn{};Xa.prototype.ValueTypeName="color";var Wa=class extends Sn{};Wa.prototype.ValueTypeName="number";var Ya=class extends ds{constructor(t,e,i,r){super(t,e,i,r)}interpolate_(t,e,i,r){let o=this.resultBuffer,c=this.sampleValues,l=this.valueSize,u=(i-e)/(r-e),f=t*l;for(let p=f+l;f!==p;f+=4)Mn.slerpFlat(o,0,c,f-l,c,f,u);return o}},Ws=class extends Sn{InterpolantFactoryMethodLinear(t){return new Ya(this.times,this.values,this.getValueSize(),t)}};Ws.prototype.ValueTypeName="quaternion";Ws.prototype.DefaultInterpolation=Or;Ws.prototype.InterpolantFactoryMethodSmooth=void 0;var wi=class extends Sn{};wi.prototype.ValueTypeName="string";wi.prototype.ValueBufferType=Array;wi.prototype.DefaultInterpolation=Nr;wi.prototype.InterpolantFactoryMethodLinear=void 0;wi.prototype.InterpolantFactoryMethodSmooth=void 0;var qa=class extends Sn{};qa.prototype.ValueTypeName="vector";var Za=class{constructor(t,e,i){let r=this,o=!1,c=0,l=0,u,f=[];this.onStart=void 0,this.onLoad=t,this.onProgress=e,this.onError=i,this.itemStart=function(p){l++,o===!1&&r.onStart!==void 0&&r.onStart(p,c,l),o=!0},this.itemEnd=function(p){c++,r.onProgress!==void 0&&r.onProgress(p,c,l),c===l&&(o=!1,r.onLoad!==void 0&&r.onLoad())},this.itemError=function(p){r.onError!==void 0&&r.onError(p)},this.resolveURL=function(p){return u?u(p):p},this.setURLModifier=function(p){return u=p,this},this.addHandler=function(p,m){return f.push(p,m),this},this.removeHandler=function(p){let m=f.indexOf(p);return m!==-1&&f.splice(m,2),this},this.getHandler=function(p){for(let m=0,_=f.length;m<_;m+=2){let v=f[m],M=f[m+1];if(v.global&&(v.lastIndex=0),v.test(p))return M}return null}}},Z0=new Za,Ja=class{constructor(t){this.manager=t!==void 0?t:Z0,this.crossOrigin="anonymous",this.withCredentials=!1,this.path="",this.resourcePath="",this.requestHeader={}}load(){}loadAsync(t,e){let i=this;return new Promise(function(r,o){i.load(t,r,e,o)})}parse(){}setCrossOrigin(t){return this.crossOrigin=t,this}setWithCredentials(t){return this.withCredentials=t,this}setPath(t){return this.path=t,this}setResourcePath(t){return this.resourcePath=t,this}setRequestHeader(t){return this.requestHeader=t,this}};Ja.DEFAULT_MATERIAL_NAME="__DEFAULT";var co=class extends Ye{constructor(t,e=1){super(),this.isLight=!0,this.type="Light",this.color=new ie(t),this.intensity=e}dispose(){}copy(t,e){return super.copy(t,e),this.color.copy(t.color),this.intensity=t.intensity,this}toJSON(t){let e=super.toJSON(t);return e.object.color=this.color.getHex(),e.object.intensity=this.intensity,this.groundColor!==void 0&&(e.object.groundColor=this.groundColor.getHex()),this.distance!==void 0&&(e.object.distance=this.distance),this.angle!==void 0&&(e.object.angle=this.angle),this.decay!==void 0&&(e.object.decay=this.decay),this.penumbra!==void 0&&(e.object.penumbra=this.penumbra),this.shadow!==void 0&&(e.object.shadow=this.shadow.toJSON()),e}},Ys=class extends co{constructor(t,e,i){super(t,i),this.isHemisphereLight=!0,this.type="HemisphereLight",this.position.copy(Ye.DEFAULT_UP),this.updateMatrix(),this.groundColor=new ie(e)}copy(t,e){return super.copy(t,e),this.groundColor.copy(t.groundColor),this}},aa=new ve,Qc=new Y,th=new Y,Ka=class{constructor(t){this.camera=t,this.bias=0,this.normalBias=0,this.radius=1,this.blurSamples=8,this.mapSize=new bt(512,512),this.map=null,this.mapPass=null,this.matrix=new ve,this.autoUpdate=!0,this.needsUpdate=!1,this._frustum=new zs,this._frameExtents=new bt(1,1),this._viewportCount=1,this._viewports=[new ke(0,0,1,1)]}getViewportCount(){return this._viewportCount}getFrustum(){return this._frustum}updateMatrices(t){let e=this.camera,i=this.matrix;Qc.setFromMatrixPosition(t.matrixWorld),e.position.copy(Qc),th.setFromMatrixPosition(t.target.matrixWorld),e.lookAt(th),e.updateMatrixWorld(),aa.multiplyMatrices(e.projectionMatrix,e.matrixWorldInverse),this._frustum.setFromProjectionMatrix(aa),i.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1),i.multiply(aa)}getViewport(t){return this._viewports[t]}getFrameExtents(){return this._frameExtents}dispose(){this.map&&this.map.dispose(),this.mapPass&&this.mapPass.dispose()}copy(t){return this.camera=t.camera.clone(),this.bias=t.bias,this.radius=t.radius,this.mapSize.copy(t.mapSize),this}clone(){return new this.constructor().copy(this)}toJSON(){let t={};return this.bias!==0&&(t.bias=this.bias),this.normalBias!==0&&(t.normalBias=this.normalBias),this.radius!==1&&(t.radius=this.radius),(this.mapSize.x!==512||this.mapSize.y!==512)&&(t.mapSize=this.mapSize.toArray()),t.camera=this.camera.toJSON(!1).object,delete t.camera.matrix,t}};var $a=class extends Ka{constructor(){super(new Kr(-5,5,5,-5,.5,500)),this.isDirectionalLightShadow=!0}},ps=class extends co{constructor(t,e){super(t,e),this.isDirectionalLight=!0,this.type="DirectionalLight",this.position.copy(Ye.DEFAULT_UP),this.updateMatrix(),this.target=new Ye,this.shadow=new $a}dispose(){this.shadow.dispose()}copy(t){return super.copy(t),this.target=t.target.clone(),this.shadow=t.shadow.clone(),this}};var rl="\\[\\]\\.:\\/",J0=new RegExp("["+rl+"]","g"),ol="[^"+rl+"]",K0="[^"+rl.replace("\\.","")+"]",$0=/((?:WC+[\/:])*)/.source.replace("WC",ol),j0=/(WCOD+)?/.source.replace("WCOD",K0),Q0=/(?:\.(WC+)(?:\[(.+)\])?)?/.source.replace("WC",ol),t_=/\.(WC+)(?:\[(.+)\])?/.source.replace("WC",ol),e_=new RegExp("^"+$0+j0+Q0+t_+"$"),n_=["material","materials","bones","map"],ja=class{constructor(t,e,i){let r=i||Se.parseTrackName(e);this._targetGroup=t,this._bindings=t.subscribe_(e,r)}getValue(t,e){this.bind();let i=this._targetGroup.nCachedObjects_,r=this._bindings[i];r!==void 0&&r.getValue(t,e)}setValue(t,e){let i=this._bindings;for(let r=this._targetGroup.nCachedObjects_,o=i.length;r!==o;++r)i[r].setValue(t,e)}bind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,i=t.length;e!==i;++e)t[e].bind()}unbind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,i=t.length;e!==i;++e)t[e].unbind()}},Se=class n{constructor(t,e,i){this.path=e,this.parsedPath=i||n.parseTrackName(e),this.node=n.findNode(t,this.parsedPath.nodeName),this.rootNode=t,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}static create(t,e,i){return t&&t.isAnimationObjectGroup?new n.Composite(t,e,i):new n(t,e,i)}static sanitizeNodeName(t){return t.replace(/\s/g,"_").replace(J0,"")}static parseTrackName(t){let e=e_.exec(t);if(e===null)throw new Error("PropertyBinding: Cannot parse trackName: "+t);let i={nodeName:e[2],objectName:e[3],objectIndex:e[4],propertyName:e[5],propertyIndex:e[6]},r=i.nodeName&&i.nodeName.lastIndexOf(".");if(r!==void 0&&r!==-1){let o=i.nodeName.substring(r+1);n_.indexOf(o)!==-1&&(i.nodeName=i.nodeName.substring(0,r),i.objectName=o)}if(i.propertyName===null||i.propertyName.length===0)throw new Error("PropertyBinding: can not parse propertyName from trackName: "+t);return i}static findNode(t,e){if(e===void 0||e===""||e==="."||e===-1||e===t.name||e===t.uuid)return t;if(t.skeleton){let i=t.skeleton.getBoneByName(e);if(i!==void 0)return i}if(t.children){let i=function(o){for(let c=0;c<o.length;c++){let l=o[c];if(l.name===e||l.uuid===e)return l;let u=i(l.children);if(u)return u}return null},r=i(t.children);if(r)return r}return null}_getValue_unavailable(){}_setValue_unavailable(){}_getValue_direct(t,e){t[e]=this.targetObject[this.propertyName]}_getValue_array(t,e){let i=this.resolvedProperty;for(let r=0,o=i.length;r!==o;++r)t[e++]=i[r]}_getValue_arrayElement(t,e){t[e]=this.resolvedProperty[this.propertyIndex]}_getValue_toArray(t,e){this.resolvedProperty.toArray(t,e)}_setValue_direct(t,e){this.targetObject[this.propertyName]=t[e]}_setValue_direct_setNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.needsUpdate=!0}_setValue_direct_setMatrixWorldNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_array(t,e){let i=this.resolvedProperty;for(let r=0,o=i.length;r!==o;++r)i[r]=t[e++]}_setValue_array_setNeedsUpdate(t,e){let i=this.resolvedProperty;for(let r=0,o=i.length;r!==o;++r)i[r]=t[e++];this.targetObject.needsUpdate=!0}_setValue_array_setMatrixWorldNeedsUpdate(t,e){let i=this.resolvedProperty;for(let r=0,o=i.length;r!==o;++r)i[r]=t[e++];this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_arrayElement(t,e){this.resolvedProperty[this.propertyIndex]=t[e]}_setValue_arrayElement_setNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.needsUpdate=!0}_setValue_arrayElement_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_fromArray(t,e){this.resolvedProperty.fromArray(t,e)}_setValue_fromArray_setNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.needsUpdate=!0}_setValue_fromArray_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.matrixWorldNeedsUpdate=!0}_getValue_unbound(t,e){this.bind(),this.getValue(t,e)}_setValue_unbound(t,e){this.bind(),this.setValue(t,e)}bind(){let t=this.node,e=this.parsedPath,i=e.objectName,r=e.propertyName,o=e.propertyIndex;if(t||(t=n.findNode(this.rootNode,e.nodeName),this.node=t),this.getValue=this._getValue_unavailable,this.setValue=this._setValue_unavailable,!t){console.warn("THREE.PropertyBinding: No target node found for track: "+this.path+".");return}if(i){let f=e.objectIndex;switch(i){case"materials":if(!t.material){console.error("THREE.PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.materials){console.error("THREE.PropertyBinding: Can not bind to material.materials as node.material does not have a materials array.",this);return}t=t.material.materials;break;case"bones":if(!t.skeleton){console.error("THREE.PropertyBinding: Can not bind to bones as node does not have a skeleton.",this);return}t=t.skeleton.bones;for(let p=0;p<t.length;p++)if(t[p].name===f){f=p;break}break;case"map":if("map"in t){t=t.map;break}if(!t.material){console.error("THREE.PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.map){console.error("THREE.PropertyBinding: Can not bind to material.map as node.material does not have a map.",this);return}t=t.material.map;break;default:if(t[i]===void 0){console.error("THREE.PropertyBinding: Can not bind to objectName of node undefined.",this);return}t=t[i]}if(f!==void 0){if(t[f]===void 0){console.error("THREE.PropertyBinding: Trying to bind to objectIndex of objectName, but is undefined.",this,t);return}t=t[f]}}let c=t[r];if(c===void 0){let f=e.nodeName;console.error("THREE.PropertyBinding: Trying to update property for track: "+f+"."+r+" but it wasn't found.",t);return}let l=this.Versioning.None;this.targetObject=t,t.needsUpdate!==void 0?l=this.Versioning.NeedsUpdate:t.matrixWorldNeedsUpdate!==void 0&&(l=this.Versioning.MatrixWorldNeedsUpdate);let u=this.BindingType.Direct;if(o!==void 0){if(r==="morphTargetInfluences"){if(!t.geometry){console.error("THREE.PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.",this);return}if(!t.geometry.morphAttributes){console.error("THREE.PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.morphAttributes.",this);return}t.morphTargetDictionary[o]!==void 0&&(o=t.morphTargetDictionary[o])}u=this.BindingType.ArrayElement,this.resolvedProperty=c,this.propertyIndex=o}else c.fromArray!==void 0&&c.toArray!==void 0?(u=this.BindingType.HasFromToArray,this.resolvedProperty=c):Array.isArray(c)?(u=this.BindingType.EntireArray,this.resolvedProperty=c):this.propertyName=r;this.getValue=this.GetterByBindingType[u],this.setValue=this.SetterByBindingTypeAndVersioning[u][l]}unbind(){this.node=null,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}};Se.Composite=ja;Se.prototype.BindingType={Direct:0,EntireArray:1,ArrayElement:2,HasFromToArray:3};Se.prototype.Versioning={None:0,NeedsUpdate:1,MatrixWorldNeedsUpdate:2};Se.prototype.GetterByBindingType=[Se.prototype._getValue_direct,Se.prototype._getValue_array,Se.prototype._getValue_arrayElement,Se.prototype._getValue_toArray];Se.prototype.SetterByBindingTypeAndVersioning=[[Se.prototype._setValue_direct,Se.prototype._setValue_direct_setNeedsUpdate,Se.prototype._setValue_direct_setMatrixWorldNeedsUpdate],[Se.prototype._setValue_array,Se.prototype._setValue_array_setNeedsUpdate,Se.prototype._setValue_array_setMatrixWorldNeedsUpdate],[Se.prototype._setValue_arrayElement,Se.prototype._setValue_arrayElement_setNeedsUpdate,Se.prototype._setValue_arrayElement_setMatrixWorldNeedsUpdate],[Se.prototype._setValue_fromArray,Se.prototype._setValue_fromArray_setNeedsUpdate,Se.prototype._setValue_fromArray_setMatrixWorldNeedsUpdate]];var q_=new Float32Array(1);var ho=class{constructor(t,e,i=0,r=1/0){this.ray=new vi(t,e),this.near=i,this.far=r,this.camera=null,this.layers=new Fs,this.params={Mesh:{},Line:{threshold:1},LOD:{},Points:{threshold:1},Sprite:{}}}set(t,e){this.ray.set(t,e)}setFromCamera(t,e){e.isPerspectiveCamera?(this.ray.origin.setFromMatrixPosition(e.matrixWorld),this.ray.direction.set(t.x,t.y,.5).unproject(e).sub(this.ray.origin).normalize(),this.camera=e):e.isOrthographicCamera?(this.ray.origin.set(t.x,t.y,(e.near+e.far)/(e.near-e.far)).unproject(e),this.ray.direction.set(0,0,-1).transformDirection(e.matrixWorld),this.camera=e):console.error("THREE.Raycaster: Unsupported camera type: "+e.type)}intersectObject(t,e=!0,i=[]){return Qa(t,this,i,e),i.sort(eh),i}intersectObjects(t,e=!0,i=[]){for(let r=0,o=t.length;r<o;r++)Qa(t[r],this,i,e);return i.sort(eh),i}};function eh(n,t){return n.distance-t.distance}function Qa(n,t,e,i){if(n.layers.test(t.layers)&&n.raycast(t,e),i===!0){let r=n.children;for(let o=0,c=r.length;o<c;o++)Qa(r[o],t,e,!0)}}var qs=class{constructor(t=1,e=0,i=0){return this.radius=t,this.phi=e,this.theta=i,this}set(t,e,i){return this.radius=t,this.phi=e,this.theta=i,this}copy(t){return this.radius=t.radius,this.phi=t.phi,this.theta=t.theta,this}makeSafe(){return this.phi=Math.max(1e-6,Math.min(Math.PI-1e-6,this.phi)),this}setFromVector3(t){return this.setFromCartesianCoords(t.x,t.y,t.z)}setFromCartesianCoords(t,e,i){return this.radius=Math.sqrt(t*t+e*e+i*i),this.radius===0?(this.theta=0,this.phi=0):(this.theta=Math.atan2(t,i),this.phi=Math.acos(ze(e/this.radius,-1,1))),this}clone(){return new this.constructor().copy(this)}};typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("register",{detail:{revision:"161"}}));typeof window<"u"&&(window.__THREE__?console.warn("WARNING: Multiple instances of Three.js being imported."):window.__THREE__="161");var ln=du(Ch(),1),ge=.0254,Cn=n=>(n==null?void 0:n.fields)||n||{},Ve=(n,t=0)=>{let e=Number(n);return Number.isFinite(e)?e:t};function de(n,t=0){if(n==null||n==="")return t;let e=parseFloat(n);return Number.isFinite(e)?typeof n=="string"&&/mm$/i.test(n)?e/ge:typeof n=="string"&&/(?:inch|in)$/i.test(n)?e*1e3:e:t}var yo=n=>n===!0||/^(?:TRUE|1)$/i.test(String(n));function In(n){let t=String(n||"").toUpperCase().replace(/[ _]/g,"");return/^MID(?:-?LAYER)?\d+$/.test(t)?"MID-LAYER"+Number(t.match(/\d+$/)[0]):t==="TOPLAYER"?"TOP":t==="BOTTOMLAYER"?"BOTTOM":t}var ll=n=>n==="TOP"||n==="BOTTOM"||/^(?:MID-LAYER|INTERNALPLANE)\d+$/.test(n);function i_(n){let t=Number(n);return t===16777217?"TOP":t===16842751?"BOTTOM":t>=16777218&&t<=16777247?"MID-LAYER"+(t-16777217):t===16973834?"TOPSOLDER":t===16973835?"BOTTOMSOLDER":null}function s_(n){let t=n.boardFields||{},e=[...new Set(Object.keys(t).map(m=>{var _;return(_=/^V9_STACK_LAYER(\d+)_(?:NAME|COPTHICK|DIELHEIGHT)$/.exec(m))==null?void 0:_[1]}).filter(m=>m!==void 0))].map(Number).sort((m,_)=>m-_),i=[];for(let m of e){let _="V9_STACK_LAYER"+m+"_",v=de(t[_+"COPTHICK"])*ge,M=de(t[_+"DIELHEIGHT"])*ge,T=i_(t[_+"LAYERID"]);(v>0||M>0)&&i.push({index:m,id:T,name:t[_+"NAME"]||"",kind:v>0?"copper":T!=null&&T.endsWith("SOLDER")?"soldermask":"dielectric",thicknessMm:v||M,source:"V9_STACK"})}let r=[],o="stored-stack";if(!i.some(m=>m.id==="TOP")||!i.some(m=>m.id==="BOTTOM")){o="display-default",r.push("\u6587\u4EF6\u7F3A\u5C11\u5B8C\u6574\u7269\u7406\u53E0\u5C42\uFF0C\u94DC\u539A/\u57FA\u6750\u91C7\u7528\u5DF2\u6807\u6CE8\u7684\u663E\u793A\u9ED8\u8BA4\u503C");let m=de(n.thicknessMil)*ge||1.6;i.length=0,i.push({id:"TOP",kind:"copper",thicknessMm:.035,source:"display-default"},{id:null,kind:"dielectric",thicknessMm:Math.max(.01,m-.07),source:"display-default"},{id:"BOTTOM",kind:"copper",thicknessMm:.035,source:"display-default"})}let c=0;for(let m of i)m.zTop=c,m.zBottom=c-m.thicknessMm,c=m.zBottom;let l=de(n.thicknessMil)*ge;l>0&&Math.abs(l+c)>.002&&r.push("\u677F\u539A\u4E0E\u5C42\u53E0\u539A\u5EA6\u4E0D\u4E00\u81F4\uFF0C\u5B9E\u4F53\u6309\u6587\u4EF6\u5C42\u53E0\u5C55\u793A");let u=Object.fromEntries(i.filter(m=>m.id).map(m=>[m.id,m])),f=u.TOP,p=u.BOTTOM;return{coverage:o,layers:i,byLayer:u,thicknessMm:-c,substrate:{zTop:f.zBottom,zBottom:p.zTop},warnings:r}}function ul(n){return Array.isArray(n)&&n.length>=3&&n.every(t=>Number.isFinite(Array.isArray(t)?t[0]:t.x)&&Number.isFinite(Array.isArray(t)?t[1]:t.y))}function Ih(n,t){return n.map(e=>[(Ve(Array.isArray(e)?e[0]:e.x)-t.x)*ge,(Ve(Array.isArray(e)?e[1]:e.y)-t.y)*ge])}function fl(n,t,e=[]){return ul(n)?[[Ih(n,t),...e.filter(ul).map(i=>Ih(i,t))]]:[]}var ys=1e6;ln.default.Error=n=>{throw new Error("PCB \u5E03\u5C14\u51E0\u4F55\u5931\u8D25\uFF1A"+n)};function Rh(n){let t=[];for(let e of n)for(let i=0;i<e.length;i++){let r=e[i].map(([o,c])=>{let l=Math.round(o*ys),u=Math.round(c*ys);if(!Number.isSafeInteger(l)||!Number.isSafeInteger(u)||Math.max(Math.abs(l),Math.abs(u))>0xfffffffffffff)throw Error("PCB \u51E0\u4F55\u5750\u6807\u8D85\u51FA\u79BB\u7EBF\u5E03\u5C14\u8303\u56F4");return{X:l,Y:u}});r.length<3||(ln.default.Clipper.Orientation(r)!==(i===0)&&r.reverse(),t.push(r))}return t}function xo(n,t,e){let i=new ln.default.Clipper;i.StrictlySimple=!0,i.PreserveCollinear=!0,i.AddPaths(Rh(n),ln.default.PolyType.ptSubject,!0),t!=null&&t.length&&i.AddPaths(Rh(t),ln.default.PolyType.ptClip,!0);let r=new ln.default.PolyTree;if(!i.Execute(e,r,ln.default.PolyFillType.pftNonZero,ln.default.PolyFillType.pftNonZero))throw Error("PCB \u5E03\u5C14\u51E0\u4F55\u672A\u5B8C\u6210");let o=[],c=u=>u.Contour().map(f=>[f.X/ys,f.Y/ys]);function l(u){!u.IsHole()&&u.Contour().length>=3&&o.push([c(u),...u.Childs().filter(f=>f.IsHole()).map(c)]),u.Childs().forEach(l)}return r.Childs().forEach(l),o}function Pn(n){let t=n.filter(e=>e==null?void 0:e.length);if(!t.length)return[];for(;t.length>1;){let e=[];for(let i=0;i<t.length;i+=32)e.push(xo(t.slice(i,i+32).flat(),null,ln.default.ClipType.ctUnion));t=e}return xo(t[0],null,ln.default.ClipType.ctUnion)}var gs=(n,t)=>n.length&&t.length?xo(n,t,ln.default.ClipType.ctIntersection):[],bn=(n,t)=>n.length&&t.length?xo(n,t,ln.default.ClipType.ctDifference):n;function Lh(n){let t=1/0,e=1/0,i=-1/0,r=-1/0;for(let o of n)for(let c of o)for(let[l,u]of c)t=Math.min(t,l),e=Math.min(e,u),i=Math.max(i,l),r=Math.max(r,u);return{minX:t,minY:e,maxX:i,maxY:r}}var r_=(n,t)=>n.maxX>=t.minX&&n.minX<=t.maxX&&n.maxY>=t.minY&&n.minY<=t.maxY;function cl(n,t){let e=Lh(n);return t.filter(i=>r_(e,Lh([i])))}function o_(n){let t=0;for(let e of n)for(let i of e)for(let r of i)t+=r.length;return t}function Ks(n,t,e,i=0){if(!(n>0&&t>0))return[];e=String(e||"ROUND").toUpperCase();let r=[];if(e==="1"||/^(ROUND|CIRCLE)$/.test(e)){let o=Math.min(n,t)/2,c=Math.abs(n-t)/2,l=n>=t;for(let u=0;u<2;u++)for(let f=0;f<=24;f++){let p=(u?Math.PI/2:-Math.PI/2)+f*Math.PI/24,m=(u?-c:c)+Math.cos(p)*o,_=Math.sin(p)*o;r.push(l?[m,_]:[-_,m])}return r}if(e==="ELLIPSE"){for(let o=0;o<48;o++){let c=o*Math.PI/24;r.push([Math.cos(c)*n/2,Math.sin(c)*t/2])}return r}if(/OCTAGON/.test(e)){let o=1-Math.SQRT1_2,c=n/2,l=t/2;return[[-c+o*n,-l],[c-o*n,-l],[c,-l+o*t],[c,l-o*t],[c-o*n,l],[-c+o*n,l],[-c,l-o*t],[-c,-l+o*t]]}if(/ROUND.*RECT|ROUNDEDRECTANGLE/.test(e)&&i>0){let o=Math.min(i,n/2,t/2);for(let c=0;c<4;c++){let l=c*Math.PI/2,u=(c===0||c===3?1:-1)*(n/2-o),f=(c<2?1:-1)*(t/2-o);for(let p=0;p<=12;p++){let m=l+p*Math.PI/24;r.push([u+Math.cos(m)*o,f+Math.sin(m)*o])}}return r}return[[-n/2,-t/2],[n/2,-t/2],[n/2,t/2],[-n/2,t/2]]}function xs(n,t,e,i,r){let o=i*Math.PI/180,c=Math.cos(o),l=Math.sin(o),u=(t-r.x)*ge,f=(e-r.y)*ge;return[[n.map(([p,m])=>[u+p*c-m*l,f+p*l+m*c])]]}function a_(n,t){var u,f;let e=Cn(n),i=t.replace("MID-LAYER","MID"),r=((u=n.geometryByLayer)==null?void 0:u[t])??((f=n.geometryByLayer)==null?void 0:f[i]);if(r)return r;if(n.geometryByLayer&&[t,i].some(p=>Object.prototype.hasOwnProperty.call(n.geometryByLayer,p)&&n.geometryByLayer[p]===null)||In(e.LAYER)!=="MULTILAYER"&&In(e.LAYER)!==t)return null;let o=t==="BOTTOM",c=t!=="TOP"&&!o;return{...n.geometry||{},xMils:de(e.X),yMils:de(e.Y),widthMils:de(o?e.BOTTOMXSIZE??e.XSIZE:c?e.MIDXSIZE??e.XSIZE:e.XSIZE),heightMils:de(o?e.BOTTOMYSIZE??e.YSIZE:c?e.MIDYSIZE??e.YSIZE:e.YSIZE),shape:o?e.BOTTOMSHAPE??e.SHAPE:c?e.MIDSHAPE??e.SHAPE:e.SHAPE,ccwRotationDegrees:Ve(e.ROTATION)}}function hl(n,t,e,i=0){let r=a_(n,t);if(!r)return[];let o=Ve(r.widthMils)*ge+2*i,c=Ve(r.heightMils)*ge+2*i,l=Ks(o,c,r.shape,Ve(r.cornerRadiusMils)*ge+i);return l.length?xs(l,Ve(r.xMils),Ve(r.yMils),Ve(r.ccwRotationDegrees),e):[]}function Uh(n,t,e,i,r,o){let c=Math.max(0,i/2-e),l=[];for(let u=0;u<2;u++)for(let f=0;f<=24;f++){let p=(u?Math.PI/2:-Math.PI/2)+f*Math.PI/24;l.push([(u?-c:c)+Math.cos(p)*e,Math.sin(p)*e])}return xs(l,n,t,r,o)}function l_(n,t){let e=Cn(n),i=n.geometry||{},r=Ve(i.ccwRotationDegrees??e.ROTATION)*Math.PI/180,o=Ve(i.holeOffsetXMils),c=Ve(i.holeOffsetYMils),l=de(i.xMils??e.X)+o*Math.cos(r)-c*Math.sin(r),u=de(i.yMils??e.Y)+o*Math.sin(r)+c*Math.cos(r),f=de(i.holeSizeMils??e.HOLESIZE??e.HOLEDIAMETER)*ge/2,p=Ve(i.holeCcwRotationDegrees??e.HOLEROTATION)+Ve(i.ccwRotationDegrees??e.ROTATION);return f>0?String(i.holeShape??e.HOLESHAPE).toUpperCase()==="SQUARE"?xs(Ks(f*2,f*2,"RECTANGLE"),l,u,p,t):Uh(l,u,f,Math.max(f*2,de(i.slotLengthMils??e.HOLESLOTLENGTH)*ge),p,t):[]}function c_(n,t,e,i,r,o){return r>0?Uh((n+e)/2,(t+i)/2,r/2,Math.hypot(e-n,i-t)*ge+r,Math.atan2(i-t,e-n)*180/Math.PI,o):[]}function h_(n,t,e){let i=Cn(n);if(t==="tracks")return c_(de(i.X1),de(i.Y1),de(i.X2),de(i.Y2),de(i.WIDTH)*ge,e);if(t==="arcs"){let o=de(i["LOCATION.X"]??i.LOCATIONX??i.X),c=de(i["LOCATION.Y"]??i.LOCATIONY??i.Y),l=de(i.RADIUS)*ge,u=de(i.WIDTH)*ge,f=Ve(i.STARTANGLE)*Math.PI/180,p=((Ve(i.ENDANGLE)-Ve(i.STARTANGLE))%360+360)%360;if(p<.001&&(p=360),!(l>0&&u>0))return[];let m=Math.max(4,Math.ceil(p/4)),_=p*Math.PI/180,v=[],M=[],T=(o-e.x)*ge,y=(c-e.y)*ge;for(let S=0;S<=m;S++){let I=f+_*S/m;v.push([T+(l+u/2)*Math.cos(I),y+(l+u/2)*Math.sin(I)]),M.unshift([T+Math.max(0,l-u/2)*Math.cos(I),y+Math.max(0,l-u/2)*Math.sin(I)])}if(p===360)return[[v,...l>u/2?[M]:[]]];let x=f+_,L=[...v];for(let S=1;S<24;S++){let I=x+S*Math.PI/24;L.push([T+l*Math.cos(x)+u/2*Math.cos(I),y+l*Math.sin(x)+u/2*Math.sin(I)])}L.push(...M);for(let S=1;S<24;S++){let I=f+Math.PI+S*Math.PI/24;L.push([T+l*Math.cos(f)+u/2*Math.cos(I),y+l*Math.sin(f)+u/2*Math.sin(I)])}return[[L]]}if(t==="fills"){let o=de(i.X1),c=de(i.Y1),l=de(i.X2),u=de(i.Y2);return xs(Ks(Math.abs(l-o)*ge,Math.abs(u-c)*ge,"RECTANGLE"),(o+l)/2,(c+u)/2,Ve(i.ROTATION),e)}let r=n.outline;if(!r){r=[];for(let o=0;o<2e4&&i["VX"+o]!==void 0;o++)r.push({x:de(i["VX"+o]),y:de(i["VY"+o])})}return fl(r,e,(n.holes||[]).map(o=>o.outline||o.points||o))}function _o(n,t){var o;let e=Cn(n),i=(o=n.solderMask)==null?void 0:o[t],r=(i==null?void 0:i.tented)??yo(e[t==="top"?"TENTEDTOP":"TENTEDBOTTOM"]);return i?{...i,tented:r}:/manual/i.test(e.SOLDERMASKEXPANSIONMODE||"")?{tented:r,expansionMil:de(e.SOLDERMASKEXPANSION_MANUAL),source:"manual"}:{tented:r,expansionMil:null,source:"unresolved"}}function Dh(n,t){let e=Cn(n),i=e.RECORD==="Via"||e.STARTLAYER!==void 0||e.ENDLAYER!==void 0,r=i?In(e.STARTLAYER):"TOP",o=i?In(e.ENDLAYER):"BOTTOM",c=t.byLayer[r],l=t.byLayer[o];if(!c||!l)return{known:!1,start:r,end:o};let u=Math.max(c.zTop,l.zTop),f=Math.min(c.zBottom,l.zBottom),p=t.layers.filter(m=>m.kind==="copper"&&m.zTop>f-1e-9&&m.zBottom<u+1e-9).map(m=>m.id);return{known:!0,start:r,end:o,zTop:u,zBottom:f,layers:p,touchesTop:p.includes("TOP"),touchesBottom:p.includes("BOTTOM")}}function Nh(n,t){return n.span.known&&n.span.zTop>t.zBottom+1e-9&&n.span.zBottom<t.zTop-1e-9}function Oh(n,t,e){let i=!1;for(let r=0,o=e.length-1;r<e.length;o=r++){let c=e[r],l=e[o];c[1]>t!=l[1]>t&&n<(l[0]-c[0])*(t-c[1])/(l[1]-c[1])+c[0]&&(i=!i)}return i}function u_(n,t,e){return e.some(i=>Oh(n,t,i[0])&&!i.slice(1).some(r=>Oh(n,t,r)))}function Fh(n){var e,i;let t=Cn(n);return((e=n.geometry)==null?void 0:e.plated)===!1||t.PLATED==="FALSE"?!1:((i=n.geometry)==null?void 0:i.plated)===!0||yo(t.PLATED)||t.RECORD==="Via"?!0:null}function f_(n,t,e,i,r){let o=0,c=new Map;for(let l of n){if(!l.span.known||Fh(l.record)!==!0||!l.area.length)continue;let u=l.span.layers.join("|");c.has(u)||c.set(u,{positions:[],layers:l.span.layers});let f=c.get(u).positions,p=!1;for(let m of l.area[0])for(let _=0,v=m.length-1;_<m.length;v=_++){let M=m[v],T=m[_];if(!u_((M[0]+T[0])/2,(M[1]+T[1])/2,t))continue;let y=l.span.zTop,x=l.span.zBottom;f.push(M[0],M[1],y,T[0],T[1],y,T[0],T[1],x,M[0],M[1],y,T[0],T[1],x,M[0],M[1],x),p=!0}p&&o++}for(let l of c.values()){if(!l.positions.length)continue;let u=new Ie;u.setAttribute("position",new Ne(l.positions,3)),u.computeVertexNormals();let f=new si({color:"#c99c52",roughness:.45,metalness:.6,side:We}),p=new Ae(u,f);p.userData={layer:"MULTILAYER",focusLayers:l.layers,physicalKind:"plated-hole-shell"},e.add(p),i.push(u,f)}r.platedHoleShells=o,r.platingThicknessSource="surface-only-no-unspecified-thickness"}function d_(n){return n.map(t=>{let e=new bi(t[0].map(i=>new bt(...i)));for(let i of t.slice(1))e.holes.push(new Si(i.map(r=>new bt(...r))));return e})}function Js(n,t,e,i,r,o,c,l){if(!n.length||!(e>t))return null;let u=new fs(d_(n),{depth:e-t,bevelEnabled:!1,steps:1,curveSegments:12});u.translate(0,0,t);let f=new si({color:r,roughness:l==="soldermask"?.56:l==="silkscreen"?.9:l==="substrate"?.88:.5,metalness:/copper|finish/.test(l)?.35:.02,side:We}),p=new Ae(u,f);return p.userData={layer:i,physicalKind:l,zBottom:t,zTop:e},o.add(p),c.push(u,f),p}function _s(n){let t=0;for(let e of n)for(let i=0;i<e.length;i++){let r=0,o=e[i];for(let c=0,l=o.length-1;c<o.length;l=c++)r+=o[l][0]*o[c][1]-o[c][0]*o[l][1];t+=(i?-1:1)*Math.abs(r)/2}return t}function Bh(n,t,e,i){var q;if(!ul(n.outline))throw Error("PCB \u7F3A\u5C11\u6709\u6548\u677F\u6846\uFF0C\u65E0\u6CD5\u5EFA\u7ACB\u4E09\u7EF4\u677F\u4F53");let r=performance.now(),o=N=>{var P;return(P=i.onBuildStage)==null?void 0:P.call(i,{phase:N,elapsedMs:performance.now()-r})},c=n.outline.map(N=>N.x),l=n.outline.map(N=>N.y),u={x:(Math.min(...c)+Math.max(...c))/2,y:(Math.min(...l)+Math.max(...l))/2},f=s_(n),p=[...f.warnings],m=fl(n.outline,u),_=Pn((n.cutouts||[]).map(N=>fl(N.outline||N,u,N.holes||[]))),v=[...n.pads||[],...n.vias||[]],M=v.map(N=>({record:N,area:l_(N,u),span:Dh(N,f)})).filter(N=>N.area.length),T=Pn(M.filter(N=>N.span.touchesTop&&N.span.touchesBottom).map(N=>N.area)),y=bn(m,_),x=bn(y,T),L=new Map,S=new Map,I=new Map,H={TOPSOLDER:[],BOTTOMSOLDER:[]},F={top:0,bottom:0},B={TOPSOLDER:0,BOTTOMSOLDER:0},et=M.filter(N=>!N.span.known).length;et&&p.push(et+" \u4E2A\u5B54\u7684\u5C42\u8303\u56F4\u4E0D\u660E\uFF0C\u672A\u628A\u5B83\u4EEC\u5047\u5B9A\u4E3A\u8D2F\u7A7F\u901A\u5B54");let ft={TOPSOLDER:bn(y,Pn(M.filter(N=>N.span.touchesTop&&!_o(N.record,"top").tented).map(N=>N.area))),BOTTOMSOLDER:bn(y,Pn(M.filter(N=>N.span.touchesBottom&&!_o(N.record,"bottom").tented).map(N=>N.area)))};o("board-and-drills");function E(N,P){P.length&&(L.has(N)||L.set(N,[]),L.get(N).push(P))}function w(N){let P=N.polygonIndex??Cn(N).POLYGON;if(P==null||P==="")return null;let W=Number(P);return Number.isInteger(W)&&W>=0&&W<(n.polygons||[]).length?W:null}for(let N of["tracks","arcs","fills","regions"])for(let P of n[N]||[]){let W=Cn(P),Z=In(W.LAYER);if(yo(W.KEEPOUT)||Z==="KEEPOUT"||P.isBoardCutout||P.semantic==="board-cutout"||yo(W.ISBOARDCUTOUT)||!ll(Z)&&!/^TOP(?:SOLDER|OVERLAY|PASTE)$|^BOTTOM(?:SOLDER|OVERLAY|PASTE)$/.test(Z))continue;let K=h_(P,N,u),$=P.isPolygonCutout||P.semantic==="polygon-cutout"||String(W.KIND)==="1",Tt=w(P);if(Z.endsWith("SOLDER"))H[Z].push(K),B[Z]++;else if($)I.has(Z)||I.set(Z,[]),I.get(Z).push({area:K,polygonIndex:Tt});else if(Tt!==null){if((q=n.polygons[Tt])!=null&&q.shelved)continue;S.has(Z)||S.set(Z,[]),S.get(Z).push({area:K,polygonIndex:Tt})}else E(Z,K)}for(let N of n.pads||[]){for(let P of f.layers.filter(W=>W.kind==="copper"))E(P.id,hl(N,P.id,u));for(let P of["top","bottom"]){let W=P==="top"?"TOP":"BOTTOM";if(!hl(N,W,u).length)continue;let K=_o(N,P);K.tented||(Number.isFinite(K.expansionMil)?H[W+"SOLDER"].push(hl(N,W,u,K.expansionMil*ge)):F[P]++)}}for(let N of n.vias||[]){let P=Cn(N),W=de(P.DIAMETER??P.WIDTH)*ge/2,Z=Dh(N,f);if(!(!(W>0)||!Z.known)){for(let K of Z.layers)E(K,xs(Ks(W*2,W*2,"ROUND"),de(P.X),de(P.Y),0,u));for(let K of["top","bottom"]){let $=K==="top"?"TOP":"BOTTOM";if(!Z.layers.includes($))continue;let Tt=_o(N,K);Tt.tented||(Number.isFinite(Tt.expansionMil)?H[$+"SOLDER"].push(xs(Ks(W*2+Tt.expansionMil*ge*2,W*2+Tt.expansionMil*ge*2,"ROUND"),de(P.X),de(P.Y),0,u)):F[K]++)}}}o("source-primitives");let J={TOPSOLDER:gs(Pn(H.TOPSOLDER),m),BOTTOMSOLDER:gs(Pn(H.BOTTOMSOLDER),m)},j={},U={},O=[];for(let N of new Set([...L.keys(),...S.keys()])){let P=f.byLayer[N];if(ll(N)&&!P){p.push("\u6E90\u8BB0\u5F55\u5305\u542B "+N+"\uFF0C\u4F46\u7269\u7406\u5C42\u53E0\u4E2D\u4E0D\u5B58\u5728\uFF0C\u4FDD\u7559\u4E8C\u7EF4\u8BB0\u5F55\u800C\u4E0D\u4F2A\u9020\u4E09\u7EF4\u5C42\u4F4D");continue}let W=P?Pn(M.filter(K=>Nh(K,P)).map(K=>K.area)):T,Z=[...L.get(N)||[]];for(let K of S.get(N)||[]){let $=Pn((I.get(N)||[]).filter(Tt=>Tt.polygonIndex===null||Tt.polygonIndex===K.polygonIndex).map(Tt=>Tt.area));Z.push(bn(K.area,cl(K.area,$)))}if(ll(N)&&o_(Z)>5e4)U[N]=Z.map(K=>bn(gs(K,y),cl(K,W))).filter(K=>K.length);else{let K=bn(y,W);j[N]=gs(Pn(Z),K)}o("boolean-"+N)}for(let N of f.layers.filter(P=>P.kind==="dielectric"))Js(bn(y,Pn(M.filter(P=>Nh(P,N)).map(P=>P.area))),N.zBottom,N.zTop,"__BOARD__","#918052",t,e,"substrate");for(let N of f.layers){if(N.kind==="copper"){let P=j[N.id]||[],W=N.id==="TOP"?J.TOPSOLDER:N.id==="BOTTOM"?J.BOTTOMSOLDER:[],Z=U[N.id],K=Z||[P],$=[],Tt=[],nt=0,dt=0,mt=0;for(let wt of K){let kt=Z?cl(wt,W):W,Ut=gs(wt,kt),k=bn(wt,kt);Tt.push(...Ut),$.push(...k),nt+=_s(wt),dt+=_s(k),mt+=_s(Ut)}let At=Js($,N.zBottom,N.zTop,N.id,"#b77c43",t,e,"covered-copper"),Pt=Js(Tt,N.zBottom,N.zTop,N.id,"#d7bb78",t,e,"exposed-finish");for(let wt of[At,Pt])wt&&(wt.userData.overlappingPrimitiveCoverage=!!Z);O.push({id:N.id,kind:"copper",zBottom:N.zBottom,zTop:N.zTop,representation:Z?"overlapping-primitives-same-material":"polygon-union",unionAreaAvailable:!Z,totalAreaMm2:Z?null:nt,coveredAreaMm2:Z?null:dt,exposedAreaMm2:Z?null:mt,primitiveAreaSumMm2:nt,primitiveCoveredSumMm2:dt,primitiveExposedSumMm2:mt,savedPolygons:Z?null:P.length,sourcePrimitiveCount:K.length})}if(N.kind==="soldermask"){let P=bn(ft[N.id],J[N.id]);Js(P,N.zBottom,N.zTop,N.id,"#17684b",t,e,"soldermask"),O.push({id:N.id,kind:"soldermask",zBottom:N.zBottom,zTop:N.zTop,areaMm2:_s(P),openingAreaMm2:_s(gs(J[N.id],ft[N.id])),explicitOpeningPrimitives:B[N.id],unresolvedPadViaOpenings:F[N.id==="TOPSOLDER"?"top":"bottom"]})}}for(let N of["TOP","BOTTOM"]){let P=N+"OVERLAY",W=N==="TOP"?0:-f.thicknessMm,Z=bn(j[P]||[],J[N+"SOLDER"]);Js(Z,N==="TOP"?W+.002:W-.006,N==="TOP"?W+.006:W-.002,P,"#f3edd9",t,e,"silkscreen")}return f_(M,y,t,e,i),o("meshes"),(F.top||F.bottom)&&p.push("\u90E8\u5206\u710A\u76D8/\u8FC7\u5B54\u963B\u710A\u6269\u5C55\u89C4\u5219\u65E0\u6CD5\u89E3\u6790\uFF08\u9876 "+F.top+" / \u5E95 "+F.bottom+"\uFF09\uFF0C\u4EC5\u4F7F\u7528\u5DF2\u786E\u8BA4\u5F00\u7A97\uFF0C\u672A\u6309\u7F13\u5B58\u503C\u731C\u6D4B"),i.boardThicknessMm=f.thicknessMm,i.boardThicknessSource=f.coverage,i.drilledHoles=[...n.pads||[],...n.vias||[]].filter(N=>de(Cn(N).HOLESIZE)>0).length,i.boardCutouts=(n.cutouts||[]).length,i.boardSizeMm=[(Math.max(...c)-Math.min(...c))*ge,(Math.max(...l)-Math.min(...l))*ge],i.layerBatches=t.children.length,i.physicalLayers={schema:"physical-stack-and-negative-mask-v2",stack:f,layerStats:O,boardAreaMm2:_s(x),boundaryOnlyPolygons:(n.polygons||[]).length,unresolvedMaskOpenings:F,unknownHoleSpans:et,holeSpans:M.map(N=>({...N.span,plated:Fh(N.record)})),pasteRendered:!1,warnings:p,constructionMs:performance.now()-r,booleanGridMm:1/ys,maxInputRoundingMm:.5/ys,contourTessellation:{ellipseSteps:48,arcMaxStepDegrees:4,capSteps:24,precisionNote:"1nm is only Boolean input grid; analytic curves and final Float32 meshes have separate discretization/storage error."},displayDefaults:{substrateColor:!0,solderMaskColor:!0,finishColor:!0,silkThicknessMm:.004},booleanContract:"B=outline-cutouts-drillsWithinLayerSpan; C=(saved copper union)\u2229B-voids; O=explicit+resolved pad/via mask; M=maskBase-O; tented holes are covered; finish=C\u2229O; covered=C-O; complex C union is rendered as same-material overlapping primitives, not a volume/union-area measurement"},{origin:u,thickness:f.thicknessMm,physicalLayers:i.physicalLayers}}var zh={type:"change"},dl={type:"start"},kh={type:"end"},vo=new vi,Vh=new an,p_=Math.cos(70*Zs.DEG2RAD),Mo=class extends wn{constructor(t,e){super(),this.object=t,this.domElement=e,this.domElement.style.touchAction="none",this.enabled=!0,this.target=new Y,this.cursor=new Y,this.minDistance=0,this.maxDistance=1/0,this.minZoom=0,this.maxZoom=1/0,this.minTargetRadius=0,this.maxTargetRadius=1/0,this.minPolarAngle=0,this.maxPolarAngle=Math.PI,this.minAzimuthAngle=-1/0,this.maxAzimuthAngle=1/0,this.enableDamping=!1,this.dampingFactor=.05,this.enableZoom=!0,this.zoomSpeed=1,this.enableRotate=!0,this.rotateSpeed=1,this.enablePan=!0,this.panSpeed=1,this.screenSpacePanning=!0,this.keyPanSpeed=7,this.zoomToCursor=!1,this.autoRotate=!1,this.autoRotateSpeed=2,this.keys={LEFT:"ArrowLeft",UP:"ArrowUp",RIGHT:"ArrowRight",BOTTOM:"ArrowDown"},this.mouseButtons={LEFT:Ai.ROTATE,MIDDLE:Ai.DOLLY,RIGHT:Ai.PAN},this.touches={ONE:Pi.ROTATE,TWO:Pi.DOLLY_PAN},this.target0=this.target.clone(),this.position0=this.object.position.clone(),this.zoom0=this.object.zoom,this._domElementKeyEvents=null,this.getPolarAngle=function(){return l.phi},this.getAzimuthalAngle=function(){return l.theta},this.getDistance=function(){return this.object.position.distanceTo(this.target)},this.listenToKeyEvents=function(V){V.addEventListener("keydown",Vt),this._domElementKeyEvents=V},this.stopListenToKeyEvents=function(){this._domElementKeyEvents.removeEventListener("keydown",Vt),this._domElementKeyEvents=null},this.saveState=function(){i.target0.copy(i.target),i.position0.copy(i.object.position),i.zoom0=i.object.zoom},this.reset=function(){i.target.copy(i.target0),i.object.position.copy(i.position0),i.object.zoom=i.zoom0,i.object.updateProjectionMatrix(),i.dispatchEvent(zh),i.update(),o=r.NONE},this.update=(function(){let V=new Y,yt=new Mn().setFromUnitVectors(t.up,new Y(0,1,0)),Nt=yt.clone().invert(),Xt=new Y,z=new Mn,Et=new Y,Mt=2*Math.PI;return function(Yt=null){let ue=i.object.position;V.copy(ue).sub(i.target),V.applyQuaternion(yt),l.setFromVector3(V),i.autoRotate&&o===r.NONE&&J(E(Yt)),i.enableDamping?(l.theta+=u.theta*i.dampingFactor,l.phi+=u.phi*i.dampingFactor):(l.theta+=u.theta,l.phi+=u.phi);let ae=i.minAzimuthAngle,pe=i.maxAzimuthAngle;isFinite(ae)&&isFinite(pe)&&(ae<-Math.PI?ae+=Mt:ae>Math.PI&&(ae-=Mt),pe<-Math.PI?pe+=Mt:pe>Math.PI&&(pe-=Mt),ae<=pe?l.theta=Math.max(ae,Math.min(pe,l.theta)):l.theta=l.theta>(ae+pe)/2?Math.max(ae,l.theta):Math.min(pe,l.theta)),l.phi=Math.max(i.minPolarAngle,Math.min(i.maxPolarAngle,l.phi)),l.makeSafe(),i.enableDamping===!0?i.target.addScaledVector(p,i.dampingFactor):i.target.add(p),i.target.sub(i.cursor),i.target.clampLength(i.minTargetRadius,i.maxTargetRadius),i.target.add(i.cursor),i.zoomToCursor&&F||i.object.isOrthographicCamera?l.radius=Z(l.radius):l.radius=Z(l.radius*f),V.setFromSpherical(l),V.applyQuaternion(Nt),ue.copy(i.target).add(V),i.object.lookAt(i.target),i.enableDamping===!0?(u.theta*=1-i.dampingFactor,u.phi*=1-i.dampingFactor,p.multiplyScalar(1-i.dampingFactor)):(u.set(0,0,0),p.set(0,0,0));let Re=!1;if(i.zoomToCursor&&F){let fe=null;if(i.object.isPerspectiveCamera){let be=V.length();fe=Z(be*f);let He=be-fe;i.object.position.addScaledVector(I,He),i.object.updateMatrixWorld()}else if(i.object.isOrthographicCamera){let be=new Y(H.x,H.y,0);be.unproject(i.object),i.object.zoom=Math.max(i.minZoom,Math.min(i.maxZoom,i.object.zoom/f)),i.object.updateProjectionMatrix(),Re=!0;let He=new Y(H.x,H.y,0);He.unproject(i.object),i.object.position.sub(He).add(be),i.object.updateMatrixWorld(),fe=V.length()}else console.warn("WARNING: OrbitControls.js encountered an unknown camera type - zoom to cursor disabled."),i.zoomToCursor=!1;fe!==null&&(this.screenSpacePanning?i.target.set(0,0,-1).transformDirection(i.object.matrix).multiplyScalar(fe).add(i.object.position):(vo.origin.copy(i.object.position),vo.direction.set(0,0,-1).transformDirection(i.object.matrix),Math.abs(i.object.up.dot(vo.direction))<p_?t.lookAt(i.target):(Vh.setFromNormalAndCoplanarPoint(i.object.up,i.target),vo.intersectPlane(Vh,i.target))))}else i.object.isOrthographicCamera&&(Re=f!==1,Re&&(i.object.zoom=Math.max(i.minZoom,Math.min(i.maxZoom,i.object.zoom/f)),i.object.updateProjectionMatrix()));return f=1,F=!1,Re||Xt.distanceToSquared(i.object.position)>c||8*(1-z.dot(i.object.quaternion))>c||Et.distanceToSquared(i.target)>0?(i.dispatchEvent(zh),Xt.copy(i.object.position),z.copy(i.object.quaternion),Et.copy(i.target),!0):!1}})(),this.dispose=function(){i.domElement.removeEventListener("contextmenu",te),i.domElement.removeEventListener("pointerdown",R),i.domElement.removeEventListener("pointercancel",Q),i.domElement.removeEventListener("wheel",ut),i.domElement.removeEventListener("pointermove",A),i.domElement.removeEventListener("pointerup",Q),i._domElementKeyEvents!==null&&(i._domElementKeyEvents.removeEventListener("keydown",Vt),i._domElementKeyEvents=null)};let i=this,r={NONE:-1,ROTATE:0,DOLLY:1,PAN:2,TOUCH_ROTATE:3,TOUCH_PAN:4,TOUCH_DOLLY_PAN:5,TOUCH_DOLLY_ROTATE:6},o=r.NONE,c=1e-6,l=new qs,u=new qs,f=1,p=new Y,m=new bt,_=new bt,v=new bt,M=new bt,T=new bt,y=new bt,x=new bt,L=new bt,S=new bt,I=new Y,H=new bt,F=!1,B=[],et={},ft=!1;function E(V){return V!==null?2*Math.PI/60*i.autoRotateSpeed*V:2*Math.PI/60/60*i.autoRotateSpeed}function w(V){let yt=Math.abs(V*.01);return Math.pow(.95,i.zoomSpeed*yt)}function J(V){u.theta-=V}function j(V){u.phi-=V}let U=(function(){let V=new Y;return function(Nt,Xt){V.setFromMatrixColumn(Xt,0),V.multiplyScalar(-Nt),p.add(V)}})(),O=(function(){let V=new Y;return function(Nt,Xt){i.screenSpacePanning===!0?V.setFromMatrixColumn(Xt,1):(V.setFromMatrixColumn(Xt,0),V.crossVectors(i.object.up,V)),V.multiplyScalar(Nt),p.add(V)}})(),q=(function(){let V=new Y;return function(Nt,Xt){let z=i.domElement;if(i.object.isPerspectiveCamera){let Et=i.object.position;V.copy(Et).sub(i.target);let Mt=V.length();Mt*=Math.tan(i.object.fov/2*Math.PI/180),U(2*Nt*Mt/z.clientHeight,i.object.matrix),O(2*Xt*Mt/z.clientHeight,i.object.matrix)}else i.object.isOrthographicCamera?(U(Nt*(i.object.right-i.object.left)/i.object.zoom/z.clientWidth,i.object.matrix),O(Xt*(i.object.top-i.object.bottom)/i.object.zoom/z.clientHeight,i.object.matrix)):(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - pan disabled."),i.enablePan=!1)}})();function N(V){i.object.isPerspectiveCamera||i.object.isOrthographicCamera?f/=V:(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - dolly/zoom disabled."),i.enableZoom=!1)}function P(V){i.object.isPerspectiveCamera||i.object.isOrthographicCamera?f*=V:(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - dolly/zoom disabled."),i.enableZoom=!1)}function W(V,yt){if(!i.zoomToCursor)return;F=!0;let Nt=i.domElement.getBoundingClientRect(),Xt=V-Nt.left,z=yt-Nt.top,Et=Nt.width,Mt=Nt.height;H.x=Xt/Et*2-1,H.y=-(z/Mt)*2+1,I.set(H.x,H.y,1).unproject(i.object).sub(i.object.position).normalize()}function Z(V){return Math.max(i.minDistance,Math.min(i.maxDistance,V))}function K(V){m.set(V.clientX,V.clientY)}function $(V){W(V.clientX,V.clientX),x.set(V.clientX,V.clientY)}function Tt(V){M.set(V.clientX,V.clientY)}function nt(V){_.set(V.clientX,V.clientY),v.subVectors(_,m).multiplyScalar(i.rotateSpeed);let yt=i.domElement;J(2*Math.PI*v.x/yt.clientHeight),j(2*Math.PI*v.y/yt.clientHeight),m.copy(_),i.update()}function dt(V){L.set(V.clientX,V.clientY),S.subVectors(L,x),S.y>0?N(w(S.y)):S.y<0&&P(w(S.y)),x.copy(L),i.update()}function mt(V){T.set(V.clientX,V.clientY),y.subVectors(T,M).multiplyScalar(i.panSpeed),q(y.x,y.y),M.copy(T),i.update()}function At(V){W(V.clientX,V.clientY),V.deltaY<0?P(w(V.deltaY)):V.deltaY>0&&N(w(V.deltaY)),i.update()}function Pt(V){let yt=!1;switch(V.code){case i.keys.UP:V.ctrlKey||V.metaKey||V.shiftKey?j(2*Math.PI*i.rotateSpeed/i.domElement.clientHeight):q(0,i.keyPanSpeed),yt=!0;break;case i.keys.BOTTOM:V.ctrlKey||V.metaKey||V.shiftKey?j(-2*Math.PI*i.rotateSpeed/i.domElement.clientHeight):q(0,-i.keyPanSpeed),yt=!0;break;case i.keys.LEFT:V.ctrlKey||V.metaKey||V.shiftKey?J(2*Math.PI*i.rotateSpeed/i.domElement.clientHeight):q(i.keyPanSpeed,0),yt=!0;break;case i.keys.RIGHT:V.ctrlKey||V.metaKey||V.shiftKey?J(-2*Math.PI*i.rotateSpeed/i.domElement.clientHeight):q(-i.keyPanSpeed,0),yt=!0;break}yt&&(V.preventDefault(),i.update())}function wt(V){if(B.length===1)m.set(V.pageX,V.pageY);else{let yt=Ft(V),Nt=.5*(V.pageX+yt.x),Xt=.5*(V.pageY+yt.y);m.set(Nt,Xt)}}function kt(V){if(B.length===1)M.set(V.pageX,V.pageY);else{let yt=Ft(V),Nt=.5*(V.pageX+yt.x),Xt=.5*(V.pageY+yt.y);M.set(Nt,Xt)}}function Ut(V){let yt=Ft(V),Nt=V.pageX-yt.x,Xt=V.pageY-yt.y,z=Math.sqrt(Nt*Nt+Xt*Xt);x.set(0,z)}function k(V){i.enableZoom&&Ut(V),i.enablePan&&kt(V)}function St(V){i.enableZoom&&Ut(V),i.enableRotate&&wt(V)}function ct(V){if(B.length==1)_.set(V.pageX,V.pageY);else{let Nt=Ft(V),Xt=.5*(V.pageX+Nt.x),z=.5*(V.pageY+Nt.y);_.set(Xt,z)}v.subVectors(_,m).multiplyScalar(i.rotateSpeed);let yt=i.domElement;J(2*Math.PI*v.x/yt.clientHeight),j(2*Math.PI*v.y/yt.clientHeight),m.copy(_)}function vt(V){if(B.length===1)T.set(V.pageX,V.pageY);else{let yt=Ft(V),Nt=.5*(V.pageX+yt.x),Xt=.5*(V.pageY+yt.y);T.set(Nt,Xt)}y.subVectors(T,M).multiplyScalar(i.panSpeed),q(y.x,y.y),M.copy(T)}function ht(V){let yt=Ft(V),Nt=V.pageX-yt.x,Xt=V.pageY-yt.y,z=Math.sqrt(Nt*Nt+Xt*Xt);L.set(0,z),S.set(0,Math.pow(L.y/x.y,i.zoomSpeed)),N(S.y),x.copy(L);let Et=(V.pageX+yt.x)*.5,Mt=(V.pageY+yt.y)*.5;W(Et,Mt)}function zt(V){i.enableZoom&&ht(V),i.enablePan&&vt(V)}function It(V){i.enableZoom&&ht(V),i.enableRotate&&ct(V)}function R(V){i.enabled!==!1&&(B.length===0&&(i.domElement.setPointerCapture(V.pointerId),i.domElement.addEventListener("pointermove",A),i.domElement.addEventListener("pointerup",Q)),ee(V),V.pointerType==="touch"?qt(V):st(V))}function A(V){i.enabled!==!1&&(V.pointerType==="touch"?gt(V):at(V))}function Q(V){switch($t(V),B.length){case 0:i.domElement.releasePointerCapture(V.pointerId),i.domElement.removeEventListener("pointermove",A),i.domElement.removeEventListener("pointerup",Q),i.dispatchEvent(kh),o=r.NONE;break;case 1:let yt=B[0],Nt=et[yt];qt({pointerId:yt,pageX:Nt.x,pageY:Nt.y});break}}function st(V){let yt;switch(V.button){case 0:yt=i.mouseButtons.LEFT;break;case 1:yt=i.mouseButtons.MIDDLE;break;case 2:yt=i.mouseButtons.RIGHT;break;default:yt=-1}switch(yt){case Ai.DOLLY:if(i.enableZoom===!1)return;$(V),o=r.DOLLY;break;case Ai.ROTATE:if(V.ctrlKey||V.metaKey||V.shiftKey){if(i.enablePan===!1)return;Tt(V),o=r.PAN}else{if(i.enableRotate===!1)return;K(V),o=r.ROTATE}break;case Ai.PAN:if(V.ctrlKey||V.metaKey||V.shiftKey){if(i.enableRotate===!1)return;K(V),o=r.ROTATE}else{if(i.enablePan===!1)return;Tt(V),o=r.PAN}break;default:o=r.NONE}o!==r.NONE&&i.dispatchEvent(dl)}function at(V){switch(o){case r.ROTATE:if(i.enableRotate===!1)return;nt(V);break;case r.DOLLY:if(i.enableZoom===!1)return;dt(V);break;case r.PAN:if(i.enablePan===!1)return;mt(V);break}}function ut(V){i.enabled===!1||i.enableZoom===!1||o!==r.NONE||(V.preventDefault(),i.dispatchEvent(dl),At(Lt(V)),i.dispatchEvent(kh))}function Lt(V){let yt=V.deltaMode,Nt={clientX:V.clientX,clientY:V.clientY,deltaY:V.deltaY};switch(yt){case 1:Nt.deltaY*=16;break;case 2:Nt.deltaY*=100;break}return V.ctrlKey&&!ft&&(Nt.deltaY*=10),Nt}function _t(V){V.key==="Control"&&(ft=!0,i.domElement.getRootNode().addEventListener("keyup",Ct,{passive:!0,capture:!0}))}function Ct(V){V.key==="Control"&&(ft=!1,i.domElement.getRootNode().removeEventListener("keyup",Ct,{passive:!0,capture:!0}))}function Vt(V){i.enabled===!1||i.enablePan===!1||Pt(V)}function qt(V){switch(Gt(V),B.length){case 1:switch(i.touches.ONE){case Pi.ROTATE:if(i.enableRotate===!1)return;wt(V),o=r.TOUCH_ROTATE;break;case Pi.PAN:if(i.enablePan===!1)return;kt(V),o=r.TOUCH_PAN;break;default:o=r.NONE}break;case 2:switch(i.touches.TWO){case Pi.DOLLY_PAN:if(i.enableZoom===!1&&i.enablePan===!1)return;k(V),o=r.TOUCH_DOLLY_PAN;break;case Pi.DOLLY_ROTATE:if(i.enableZoom===!1&&i.enableRotate===!1)return;St(V),o=r.TOUCH_DOLLY_ROTATE;break;default:o=r.NONE}break;default:o=r.NONE}o!==r.NONE&&i.dispatchEvent(dl)}function gt(V){switch(Gt(V),o){case r.TOUCH_ROTATE:if(i.enableRotate===!1)return;ct(V),i.update();break;case r.TOUCH_PAN:if(i.enablePan===!1)return;vt(V),i.update();break;case r.TOUCH_DOLLY_PAN:if(i.enableZoom===!1&&i.enablePan===!1)return;zt(V),i.update();break;case r.TOUCH_DOLLY_ROTATE:if(i.enableZoom===!1&&i.enableRotate===!1)return;It(V),i.update();break;default:o=r.NONE}}function te(V){i.enabled!==!1&&V.preventDefault()}function ee(V){B.push(V.pointerId)}function $t(V){delete et[V.pointerId];for(let yt=0;yt<B.length;yt++)if(B[yt]==V.pointerId){B.splice(yt,1);return}}function Gt(V){let yt=et[V.pointerId];yt===void 0&&(yt=new bt,et[V.pointerId]=yt),yt.set(V.pageX,V.pageY)}function Ft(V){let yt=V.pointerId===B[0]?B[1]:B[0];return et[yt]}i.domElement.addEventListener("contextmenu",te),i.domElement.addEventListener("pointerdown",R),i.domElement.addEventListener("pointercancel",Q),i.domElement.addEventListener("wheel",ut,{passive:!1}),i.domElement.getRootNode().addEventListener("keydown",_t,{passive:!0,capture:!0}),this.update()}};var So=.0254,m_=6,Hh=2345727;function g_(n,t){let e=n.footprintBounds;if(!e||![e.x,e.y,e.width,e.height].every(Number.isFinite)||e.width<=0||e.height<=0||!["top","bottom"].includes(n.side))return null;let i=(e.x-t.origin.x)*So,r=(e.y-t.origin.y)*So;return{component:n,minX:i,minY:r,maxX:i+e.width*So,maxY:r+e.height*So,area:e.width*e.height}}function __(n,t,e,i){let r=new Map(e.map(y=>[y.index,t[y.componentIndex]])),o=t.map(y=>g_(y,i)).filter(Boolean).sort((y,x)=>y.area-x.area),c=new Map(o.map(y=>[y.component,y])),l=[],u=[],f=new Map,p=0;function m(){for(;p<n.children.length;p++){let y=n.children[p];if(!y.isMesh)continue;let{bodyIndex:x,physicalKind:L}=y.userData;if(L==="substrate"&&l.push(y),!r.has(x))continue;u.push(y);let S=r.get(x);S&&(f.has(S)||f.set(S,[]),f.get(S).push(y))}}let _=y=>{var x;return(x=f.get(y))==null?void 0:x.some(L=>L.visible)},v=y=>(f.get(y)||[]).filter(x=>x.visible),M=new an(new Y(0,0,1));function T(y){m();let x=y.intersectObjects(u.filter(F=>F.visible),!1)[0],L=y.intersectObjects(l,!1)[0];if(x&&(!L||x.distance<=L.distance+.002)){let F=r.get(x.object.userData.bodyIndex);return F?{component:F,point:x.point,meshes:v(F)}:null}if(!L||Math.abs(y.ray.direction.z)<1e-6)return null;let S=y.ray.direction.z<0?"top":"bottom";M.constant=S==="top"?0:i.thickness;let I=y.ray.intersectPlane(M,new Y);if(!I)return null;let H=o.find(F=>F.component.side===S&&I.x>=F.minX&&I.x<=F.maxX&&I.y>=F.minY&&I.y<=F.maxY&&!_(F.component));return H?{component:H.component,point:I,footprint:H}:null}return{pick:T,addNewMeshes:m,visibleMeshes:v,footprintFor:y=>c.get(y)}}function y_(n,t){let e=n.ownerDocument,i=e.createElement("strong");i.className="cad-3d-selection-name",i.textContent=t.designator||"\u5143\u4EF6";let r={top:"\u9876\u5C42",bottom:"\u5E95\u5C42"}[t.side],o=[["\u53C2\u6570",t.comment],["\u5C01\u88C5",t.footprint],["\u578B\u53F7",[t.comment,t.footprint].includes(t.libraryReference)?"":t.libraryReference],["\u8BF4\u660E",t.description],["\u677F\u9762",r]].filter(([,l])=>l),c=e.createElement("dl");for(let[l,u]of o){let f=e.createElement("dt"),p=e.createElement("dd");f.textContent=l,p.textContent=u,c.append(f,p)}n.replaceChildren(i),o.length&&n.append(c)}function Gh({container:n,canvas:t,scene:e,group:i,camera:r,components:o,bodies:c,info:l,onChange:u}){let f=__(i,o,c,l),p=new vn;e.add(p);let m=new hs({color:Hh,side:We,transparent:!0,opacity:.54,depthWrite:!1,polygonOffset:!0,polygonOffsetFactor:-2,polygonOffsetUnits:-2}),_=new Mi({color:Hh,depthWrite:!1}),v=n.ownerDocument.createElement("div");v.className="cad-3d-selection",v.setAttribute("role","status"),v.setAttribute("aria-label","\u9009\u4E2D\u5143\u4EF6"),v.hidden=!0,n.appendChild(v),t.tabIndex=0;let M=new ho,T=new bt,y=new Y,x=new Y,L=null,S=null,I=null,H=null;function F(){if(!L)return;let{clientWidth:O,clientHeight:q}=n,N=L.component.side,P=N==="top"&&r.position.z<-l.thickness||N==="bottom"&&r.position.z>0;y.copy(L.point).project(r);let W=P||Math.abs(y.x)>1||Math.abs(y.y)>1||Math.abs(y.z)>1||O<=0||q<=0;if(v.hidden!==W&&(v.hidden=W),W)return;let Z=(y.x+1)*O/2,K=(1-y.y)*q/2,$=8,Tt=14;(!H||O!==H.viewportWidth||q!==H.viewportHeight)&&(H={viewportWidth:O,viewportHeight:q,width:v.offsetWidth,height:v.offsetHeight});let nt=Z+Tt+H.width>O-$?Z-Tt-H.width:Z+Tt,dt=Math.max($,Math.min(O-H.width-$,nt)),mt=Math.max($,Math.min(q-H.height-$,K-H.height/2));v.style.transform=`translate(${Math.round(dt)}px, ${Math.round(mt)}px)`}function B(O){if(!O&&!L)return;let q=(O==null?void 0:O.component)!==(L==null?void 0:L.component);if(p.clear(),I==null||I.dispose(),I=null,L=O,v.hidden=!0,H=null,O){if(O.meshes)for(let N of O.meshes){let P=new Ae(N.geometry,m);P.matrix.copy(N.matrixWorld),P.matrixAutoUpdate=!1,P.renderOrder=10,p.add(P)}else{let{minX:N,minY:P,maxX:W,maxY:Z}=O.footprint,K=O.component.side==="top"?.06:-l.thickness-.06;I=new Ie().setFromPoints([new Y(N,P,K),new Y(W,P,K),new Y(W,Z,K),new Y(N,Z,K)]);let $=new no(I,_);$.renderOrder=10,p.add($)}q&&y_(v,O.component),F()}else v.replaceChildren();u()}function et(){if(f.addNewMeshes(),!L)return;let{component:O,point:q}=L,N=L.meshes||[],P=f.visibleMeshes(O);if(P.length===N.length&&P.every(($,Tt)=>$===N[Tt]))return;if(P.length){let $=new sn;i.updateMatrixWorld(!0);for(let Tt of P)$.expandByObject(Tt);B({component:O,point:$.getCenter(new Y),meshes:P});return}let W=f.footprintFor(O),Z=O.side==="bottom"?-l.thickness:0,K=W&&new Y(Zs.clamp(q.x,W.minX,W.maxX),Zs.clamp(q.y,W.minY,W.maxY),Z);B(W?{component:O,point:K,footprint:W}:null)}function ft(O){S=O.isPrimary&&O.button===0&&!O.altKey&&!O.ctrlKey&&!O.metaKey&&!O.shiftKey?{id:O.pointerId,x:O.clientX,y:O.clientY}:null}function E(O){return Math.hypot(O.clientX-S.x,O.clientY-S.y)>m_}function w(O){(S==null?void 0:S.id)===O.pointerId&&E(O)&&(S=null)}function J(O){if((S==null?void 0:S.id)!==O.pointerId)return;let q=E(O);if(S=null,q)return;let N=t.getBoundingClientRect();if(!N.width||!N.height||O.clientX<N.left||O.clientX>N.right||O.clientY<N.top||O.clientY>N.bottom)return;T.set((O.clientX-N.left)/N.width*2-1,1-(O.clientY-N.top)/N.height*2),r.updateMatrixWorld(),i.updateMatrixWorld(!0),M.setFromCamera(T,r);let P=x.set(0,0,-1).transformDirection(r.matrixWorld).dot(M.ray.direction);P>0&&(M.near=r.near/P,M.far=r.far/P,B(f.pick(M)))}function j(){S=null}function U(O){O.key==="Escape"&&L&&(B(null),O.stopPropagation())}return t.addEventListener("pointerdown",ft),t.addEventListener("pointermove",w),t.addEventListener("pointerup",J),t.addEventListener("pointercancel",j),t.addEventListener("keydown",U),{update:F,refreshMeshes:et,getSelected(){return L?{id:L.component.id,designator:L.component.designator}:null},dispose(){t.removeEventListener("pointerdown",ft),t.removeEventListener("pointermove",w),t.removeEventListener("pointerup",J),t.removeEventListener("pointercancel",j),t.removeEventListener("keydown",U),v.remove(),p.removeFromParent(),I==null||I.dispose(),m.dispose(),_.dispose()}}}function Xh(n=()=>performance.now()){let t=null,e=0,i=null,r;return{get visible(){return t===null},get resume(){return i},activeTime(){return(t??n())-e},setVisible(o){return o===(t===null)?!1:(o?(e+=n()-t,t=null,r(),i=null):(t=n(),i=new Promise(c=>{r=c})),!0)}}}function x_(n){let t=2166136261,e=Math.max(1,Math.floor(n.length/64));for(let i=0;i<n.length;i+=e)t=Math.imul(t^n[i],16777619);return t}function v_(n,t){if(n.length!==t.length)return!1;for(let e=0;e<n.length;e++)if(n[e]!==t[e])return!1;return!0}async function Wh(n,t){let{getCached:e,setCached:i,readBytes:r,createWorker:o,onModel:c,onError:l,onProgress:u,getTimeRemaining:f,guard:p,maxBytes:m,waitBeforeConversion:_}=t,v=[],M=0,T=0,y=0,x;async function L(S){_&&(await _(),p());let I=m-T;if(I<=0)throw new Error("\u5D4C\u5165\u6A21\u578B\u8D85\u51FA\u79BB\u7EBF\u5185\u5B58\u9650\u5236");if(S.embedded===!1)throw new Error(S.error||"\u6587\u4EF6\u7F3A\u5C11\u5D4C\u5165\u6A21\u578B");let H=await r(S,I);if(p(),!(H instanceof Uint8Array)||!H.length)throw new Error(S.error||"\u6587\u4EF6\u7F3A\u5C11\u5D4C\u5165\u6A21\u578B");if(H.length>I)throw new Error("\u5D4C\u5165\u6A21\u578B\u8D85\u51FA\u79BB\u7EBF\u5185\u5B58\u9650\u5236");T+=H.length;let F=x_(H),B=v.find(E=>E.fingerprint===F&&v_(E.bytes,H));if(B)return{geometry:B.geometry,kind:"identical"};let et=H.length<=8388608;if(et)for(;M+H.length>8388608;)M-=v.shift().bytes.length;x||=o();let ft;try{ft=await x.load(H,!et)}catch(E){throw x.dispose(),x=null,E}return p(),et&&(v.push({fingerprint:F,bytes:H,geometry:ft}),M+=H.length),{geometry:ft,kind:"converted"}}try{for(let S of n){p();try{let I=e(S.index),H=I?{geometry:I,kind:"cached"}:await L(S);I||i(S.index,H.geometry),c(S,H.geometry,H.kind)}catch(I){p(),l(S,I)}if(u(++y,n.length),f()<0)break}}finally{x==null||x.dispose()}return{done:y,timedOut:y<n.length}}var ri="geometry",vs="entries",$s="meta",Ms=()=>new DOMException("Geometry cache operation cancelled","AbortError");function pl(n,t){if(!Number.isFinite(n)||!Number.isSafeInteger(t)||t<0)throw new RangeError("Invalid calendar date or months");let e=new Date(n);if(!Number.isFinite(e.getTime()))throw new RangeError("Invalid calendar date");let i=e.getUTCDate();e.setUTCDate(1),e.setUTCMonth(e.getUTCMonth()+t);let r=new Date(e.getTime());if(r.setUTCMonth(r.getUTCMonth()+1),r.setUTCDate(0),e.setUTCDate(Math.min(i,r.getUTCDate())),!Number.isFinite(e.getTime()))throw new RangeError("Calendar date out of range");return e.getTime()}function ml(n){let t=new Map,e=new Map,i=0;function r(u){return t.has(u)||(t.set(u,t.size),i+=u.byteLength),t.get(u)}function o(u){if(u===null||typeof u=="string"||typeof u=="boolean")return u;if(typeof u=="number")return Number.isFinite(u)?u:{number:String(u)};if(typeof u>"u")return{undefined:!0};if(typeof u!="object")throw new TypeError("Unsupported geometry cache metadata");if(ArrayBuffer.isView(u)){if(Object.prototype.toString.call(u.buffer)!=="[object ArrayBuffer]")throw new TypeError("Shared buffers are not geometry cache payloads");return{view:Object.prototype.toString.call(u).slice(8,-1),buffer:r(u.buffer),offset:u.byteOffset,bytes:u.byteLength}}if(Object.prototype.toString.call(u)==="[object ArrayBuffer]")return{buffer:r(u),bytes:u.byteLength};if(e.has(u))return{ref:e.get(u)};let f=e.size;if(e.set(u,f),Array.isArray(u)){let p=v=>{let M=Object.getOwnPropertyDescriptor(u,v);if(!M)return{hole:!0};if(!("value"in M))throw new TypeError("Accessor metadata is not a geometry cache payload");return o(M.value)},m=Array.from({length:u.length},(v,M)=>p(String(M))),_=Object.keys(u).filter(v=>!/^(0|[1-9]\d*)$/.test(v)||Number(v)>=u.length).map(v=>[v,p(v)]);return{id:f,array:m,properties:_}}if(u instanceof Date)return{id:f,date:Date.prototype.toISOString.call(u)};if(u instanceof Map)return{id:f,map:[...Map.prototype.entries.call(u)].map(([p,m])=>[o(p),o(m)])};if(u instanceof Set)return{id:f,set:[...Set.prototype.values.call(u)].map(o)};if(Object.prototype.toString.call(u)!=="[object Object]")throw new TypeError("Unsupported geometry cache object");return{id:f,object:Object.keys(u).map(p=>{let m=Object.getOwnPropertyDescriptor(u,p);if(!m||!("value"in m))throw new TypeError("Accessor metadata is not a geometry cache payload");return[p,o(m.value)]})}}let c=new TextEncoder().encode(JSON.stringify(o(n))).byteLength,l=i+c;if(!Number.isSafeInteger(l))throw new RangeError("Geometry cache size out of range");return l}function Yh(n,t){var r;if(!n||typeof n!="object"||!Array.isArray(t))throw new TypeError("Invalid geometry group");let e=ml([n,t]),i=new Set;for(let o=0;o<t.length;o++){let c=(r=Object.getOwnPropertyDescriptor(t,String(o)))==null?void 0:r.value;if(!Array.isArray(c)||c.length!==2||!Number.isSafeInteger(c[0])||c[0]<0||i.has(c[0]))throw new TypeError("Invalid STEP group");i.add(c[0])}return e}function qh({schema:n,maxBytes:t=1e8,months:e=6,indexedDB:i=globalThis.indexedDB,now:r=()=>Date.now(),name:o="powertest-cad-geometry"}={}){if(typeof n!="string"||!n||n.length>200)throw new TypeError("Geometry cache schema required");if(!Number.isSafeInteger(t)||t<1||!Number.isSafeInteger(e)||e<1||typeof r!="function")throw new RangeError("Invalid geometry cache policy");if(typeof o!="string"||!o)throw new TypeError("Geometry cache database name required");let c=o,l=null,u=!!i,f=Promise.resolve(),p=0,m=null,_=new Map,v=w=>_.get(w)||0,M=w=>({epoch:p,revision:v(w)}),T=(w,J)=>J.epoch===p&&J.revision===v(w);function y(w){if(typeof w!="string"||!w)throw new TypeError("Geometry cache key required")}function x(w){if(w===null?(p++,_.clear()):_.set(w,v(w)+1),(m==null?void 0:m.kind)==="put"&&(w===null||m.key===w)){m.reason="stale";try{m.tx.abort()}catch{}}}function L(){return!i||!u?Promise.resolve(null):l||(l=new Promise(w=>{let J,j=!1,U=O=>{j?O==null||O.close():(j=!0,w(O))};try{J=i.open(c,1)}catch{u=!1,U(null);return}J.onupgradeneeded=()=>{let O=J.result;O.objectStoreNames.contains(ri)||O.createObjectStore(ri,{keyPath:"key"}),O.objectStoreNames.contains(vs)||O.createObjectStore(vs,{keyPath:"key"}),O.objectStoreNames.contains($s)||O.createObjectStore($s,{keyPath:"key"})},J.onsuccess=()=>{let O=J.result;O.onversionchange=()=>{O.close(),l=null},U(O)},J.onerror=J.onblocked=()=>{u=!1,U(null)}}),l)}function S(w,J){if(w!=null&&w.aborted)return Promise.reject(Ms());let j=f.then(()=>{if(w!=null&&w.aborted)throw Ms();return J()});return f=j.catch(()=>{}),w?new Promise((U,O)=>{let q=!1,N=(W,Z)=>{q||(q=!0,w.removeEventListener("abort",P),W(Z))},P=()=>N(O,Ms());w.addEventListener("abort",P,{once:!0}),j.then(W=>N(U,W),W=>N(O,W)),w.aborted&&P()}):j}async function I(w,J,j,U,O,q){if(U!=null&&U.aborted)throw Ms();if(w==="put"&&!T(J,j))return{...O,reason:"stale"};let N=await L();if(U!=null&&U.aborted)throw Ms();return w==="put"&&!T(J,j)?{...O,reason:"stale"}:N?new Promise((P,W)=>{let Z,K=O,$=null;try{Z=N.transaction([ri,vs,$s],"readwrite")}catch{P(O);return}let Tt={tx:Z,key:J,kind:w,reason:null};m=Tt;let nt=()=>{Tt.reason="aborted";try{Z.abort()}catch{}},dt=()=>{U==null||U.removeEventListener("abort",nt),m===Tt&&(m=null)};if(Z.oncomplete=()=>{dt(),P(w==="get"&&!T(J,j)?null:K)},Z.onabort=()=>{var Pt;if(dt(),Tt.reason==="aborted"||U!=null&&U.aborted){W(Ms());return}P(O===null?null:{...O,reason:Tt.reason||$||((Pt=Z.error)==null?void 0:Pt.name)||"storage-error"})},Z.onerror=()=>{var Pt;$=((Pt=Z.error)==null?void 0:Pt.name)||"storage-error"},U==null||U.addEventListener("abort",nt,{once:!0}),U!=null&&U.aborted){nt();return}let mt=Z.objectStore($s),At=mt.get("schema");At.onsuccess=H(Z,()=>{var Pt;((Pt=At.result)==null?void 0:Pt.value)!==n&&(Z.objectStore(ri).clear(),Z.objectStore(vs).clear(),mt.clear(),mt.put({key:"schema",value:n})),q(Z,wt=>{K=wt})})}):O}function H(w,J){return()=>{try{J()}catch{(m==null?void 0:m.tx)===w&&(m.reason="invalid-payload");try{w.abort()}catch{}}}}function F(w,J){let j=w.objectStore(vs),U=j.getAll();U.onsuccess=H(w,()=>J(j,U.result))}function B(w,J,j){J.delete(j),w.objectStore(ri).delete(j)}function et(w,J,j,U){let O=[],q=[];for(let N of j)!Number.isFinite(N.expiresAt)||N.expiresAt<=U?(B(w,J,N.key),q.push(N.key)):O.push(N);return O.sort((N,P)=>N.order-P.order),{kept:O,evicted:q}}function ft(w,J,j,U){let O=j.reduce((q,N)=>q+N.bytes,0);for(;O>=t&&j.length;){let q=j.shift();B(w,J,q.key),U.push(q.key),O-=q.bytes}return O}return{get(w,{signal:J}={}){y(w);let j=M(w);return S(J,()=>I("get",w,j,J,null,(U,O)=>{let q=U.objectStore(vs),N=q.get(w);N.onsuccess=H(U,()=>{let P=N.result;if(!P||!T(w,j)){O(null);return}if(P.schema!==n||!Number.isFinite(P.expiresAt)||P.expiresAt<=r()){B(U,q,w),O(null);return}let W=U.objectStore(ri).get(w);W.onsuccess=H(U,()=>{if(!W.result||!T(w,j)){O(null);return}if(P.expiresAt<=r()){B(U,q,w),O(null);return}O({...W.result,...P})})})}))},put(w,{value:J,steps:j=[],expectedCreatedAt:U,expectedExpiresAt:O}={},{signal:q}={}){y(w);let N=M(w),P=U!==void 0||O!==void 0;return S(q,async()=>{let W;try{if(W=Yh(J,j),P&&(!Number.isFinite(U)||!Number.isFinite(O)||O<=U))throw new TypeError("Invalid expected cache lifetime")}catch{return{ok:!1,reason:"invalid-payload",evictedKeys:[],bytes:0}}let Z={ok:!1,reason:"unavailable",evictedKeys:[],bytes:W};return W>=t?{...Z,reason:"oversize"}:I("put",w,N,q,Z,(K,$)=>{F(K,(Tt,nt)=>{if(!T(w,N)){m.reason="stale",K.abort();return}let dt=r(),mt=nt.find(k=>k.key===w),{kept:At,evicted:Pt}=et(K,Tt,nt,dt),wt=At.find(k=>k.key===w);if(P&&dt>=O||!P&&mt&&!wt){$({ok:!1,reason:"expired",evictedKeys:[...new Set(Pt)],bytes:W});return}if(P&&(!wt||wt.createdAt!==U||wt.expiresAt!==O)){$({ok:!1,reason:"stale",evictedKeys:[...new Set(Pt)],bytes:W});return}let kt=K.objectStore($s),Ut=kt.get("order");Ut.onsuccess=H(K,()=>{var It;if(wt&&r()>=wt.expiresAt||P&&r()>=O){B(K,Tt,w),Pt.push(w),$({ok:!1,reason:"expired",evictedKeys:[...new Set(Pt)],bytes:W});return}if(W=Yh(J,j),Z.bytes=W,W>=t){m.reason="oversize",K.abort();return}let k=wt?wt.order:(((It=Ut.result)==null?void 0:It.value)||0)+1;if(!Number.isSafeInteger(k)){m.reason="order-exhausted",K.abort();return}let St=wt?wt.createdAt:dt,ct=wt?wt.expiresAt:pl(St,e),vt={key:w,schema:n,createdAt:St,expiresAt:ct,order:k,bytes:W};wt||kt.put({key:"order",value:k});let ht=At.filter(R=>R.key!==w);ht.push(vt),ht.sort((R,A)=>R.order-A.order),Tt.put(vt),K.objectStore(ri).put({key:w,value:J,steps:j}),ft(K,Tt,ht,Pt);let zt=ht.some(R=>R.key===w);$({ok:zt,...zt?{}:{reason:"fifo-evicted"},createdAt:St,expiresAt:ct,order:k,evictedKeys:[...new Set(Pt.filter(R=>!zt||R!==w))],bytes:W})})})})})},delete(w,{signal:J}={}){return y(w),x(w),S(J,()=>I("delete",w,null,J,{ok:!1,deleted:!1,evictedKeys:[],bytes:0},(j,U)=>{F(j,(O,q)=>{let N=q.some(P=>P.key===w);B(j,O,w),U({ok:!0,deleted:N,evictedKeys:N?[w]:[],bytes:q.filter(P=>P.key!==w).reduce((P,W)=>P+W.bytes,0)})})}))},clear({signal:w}={}){return x(null),S(w,()=>I("clear",null,null,w,{ok:!1,deleted:!1,evictedKeys:[],bytes:0},(J,j)=>{F(J,(U,O)=>{U.clear(),J.objectStore(ri).clear(),j({ok:!0,deleted:O.length>0,evictedKeys:O.map(q=>q.key),bytes:0})})}))},sweep({signal:w}={}){return S(w,()=>I("sweep",null,null,w,{ok:!1,evictedKeys:[],bytes:0},(J,j)=>{F(J,(U,O)=>{let{kept:q,evicted:N}=et(J,U,O,r()),P=ft(J,U,q,N);j({ok:!0,evictedKeys:[...new Set(N)],bytes:P})})}))},stats({signal:w}={}){let J={available:!1,entries:0,bytes:0,maxBytes:t,months:e,schema:n};return S(w,()=>I("stats",null,null,w,J,(j,U)=>{F(j,(O,q)=>{let{kept:N,evicted:P}=et(j,O,q,r()),W=ft(j,O,N,P);U({available:!0,entries:N.length,bytes:W,maxBytes:t,months:e,schema:n,evictedKeys:[...new Set(P)]})})}))}}}function oi(){return new DOMException("\u5DF2\u53D6\u6D88\u4E09\u7EF4\u51C6\u5907","AbortError")}function Zh(n){return{bytes:ml(n)}}function Jh(n={}){let t=n.maxBytes??1e8,e=n.months??6,i=n.now||Date.now,r=n.setTimer||setTimeout,o=n.clearTimer||clearTimeout,c=n.store||null,l=new Map,u=new Map,f=null,p=0,m=0,_=null,v=null,M={hits:0,diskHits:0,misses:0,joins:0,evictions:0,expired:0,cancelled:0,stepHits:0,writeFailures:0},T=P=>[P.value,[...P.steps]],y=()=>({bytes:[...l.values()].reduce((P,W)=>P+W.bytes,0)}),x=P=>l.get(P.key)===P;function L(P,...W){if(!c)return Promise.resolve(null);try{return Promise.resolve(c[P](...W)).catch(()=>null)}catch{return Promise.resolve(null)}}function S(P,W=!1){x(P)&&l.delete(P.key),P.steps.clear(),!P.users&&P.state!=="pending"&&(P.value=null,P.promise=null),W&&P.persistent&&L("delete",P.key)}function I(){f!==null&&(o(f),f=null);let P=1/0;for(let W of l.values())P=Math.min(P,W.expiresAt);Number.isFinite(P)&&(f=r(()=>{f=null,et()},Math.min(864e5,Math.max(0,P-i()))))}function H(P){for(let W of P||[]){let Z=l.get(W);Z&&S(Z)}}function F(){return v||(v=L("sweep").then(P=>{P&&H(P.evictedKeys),I()})),v}function B(P){return P.expiresAt>i()?!1:(x(P)&&(S(P,!0),M.expired++),!0)}function et(P=!0){let W=i();for(let Z of[...l.values()])Z.expiresAt<=W&&(S(Z,!0),M.expired++);P&&c&&(v?L("sweep").then(Z=>{Z&&H(Z.evictedKeys),I()}):F()),I()}function ft(){return[...l.values()].sort((P,W)=>Number(W.persisted)-Number(P.persisted)||P.order-W.order||P.createdAt-W.createdAt)[0]}function E(P){for(;y().bytes>=t;){let W=ft();if(!W){S(P);break}S(W,!0),M.evictions++}I()}function w(P){return P.bytes=Zh(T(P)).bytes,P.bytes>=t?!1:(l.set(P.key,P),E(P),x(P))}function J(P){if(B(P)||!c||!P.persistent||!x(P)||P.controller.signal.aborted)return Promise.resolve();if(P.writePromise)return P.writePromise;if(!P.dirty)return Promise.resolve();P.dirty=!1,m++;let W={value:P.value,steps:[...P.steps],...P.persisted?{expectedCreatedAt:P.createdAt,expectedExpiresAt:P.expiresAt}:{}};return P.writePromise=Promise.resolve().then(()=>x(P)&&!P.controller.signal.aborted?c.put(P.key,W,{signal:P.controller.signal}):null).then(Z=>{if(Z&&H(Z.evictedKeys),!(!x(P)||P.controller.signal.aborted)){if(_=Z?{ok:Z.ok,reason:Z.reason||null,bytes:Z.bytes}:{ok:!1,reason:"unavailable"},!(Z!=null&&Z.ok)){M.writeFailures++,S(P);return}P.createdAt=Z.createdAt,P.expiresAt=Z.expiresAt,P.order=Z.order,P.persisted=!0,p=Math.max(p,Z.order||0),I()}}).catch(()=>{x(P)&&(M.writeFailures++,S(P))}).finally(()=>{if(m--,P.writePromise=null,P.dirty)return J(P)}),P.writePromise}function j(P){P.cancelled||P.state!=="pending"||(P.cancelled=!0,M.cancelled++,u.get(P.key)===P&&u.delete(P.key),P.controller.abort(),P.rejectCancellation(oi()))}function U(P,W,Z={}){let K=Z.signal;if(K!=null&&K.aborted)return Promise.reject(oi());et(!1);let $=l.get(P)||u.get(P),Tt=$?$.state==="pending"?"joined":"hit":"miss";if($)$.state==="pending"?M.joins++:M.hits++;else{M.misses++,$={key:P,state:"pending",users:0,cancelled:!1,controller:new AbortController,steps:new Map,value:null,persistent:Z.persistent!==!1,persisted:!1,createdAt:null,expiresAt:1/0,order:null,diskHit:!1,dirty:!1,writePromise:null,bytes:0},u.set(P,$);let nt=new Promise((mt,At)=>{$.rejectCancellation=At}),dt=Promise.resolve().then(async()=>{if($.cancelled||(c&&$.persistent&&await F(),$.cancelled))throw oi();let mt=c&&$.persistent?await c.get(P,{signal:$.controller.signal}).catch(At=>{if($.controller.signal.aborted||(At==null?void 0:At.name)==="AbortError")throw At;return null}):null;if($.cancelled)throw oi();return mt&&mt.expiresAt>i()?($.createdAt=mt.createdAt,$.expiresAt=mt.expiresAt,$.order=mt.order,p=Math.max(p,mt.order||0),$.steps=new Map(mt.steps||[]),$.diskHit=!0,$.persisted=!0,M.diskHits++,mt.value):W({signal:$.controller.signal})});$.promise=Promise.race([dt,nt]).then(mt=>{if($.cancelled||u.get(P)!==$)throw oi();return u.delete(P),$.value=mt,$.state="ready",$.diskHit||($.createdAt=i(),$.expiresAt=pl($.createdAt,e),$.order=++p),$.users&&w($)&&!$.diskHit&&($.dirty=!0,J($)),mt},mt=>{throw u.get(P)===$&&u.delete(P),$.state="failed",mt})}return $.users++,I(),new Promise((nt,dt)=>{let mt=!1,At=!1;function Pt(){mt||(mt=!0,K==null||K.removeEventListener("abort",wt),$.users--,x($)&&!B($)&&$.dirty&&J($),$.users||($.state==="pending"?j($):x($)||S($)),I())}function wt(){Pt(),At||(At=!0,dt(oi()))}K==null||K.addEventListener("abort",wt,{once:!0}),$.promise.then(()=>{mt||(At=!0,nt({get value(){return mt?null:$.value},release:Pt,get status(){return Tt==="miss"&&$.diskHit?"disk-hit":Tt},flush(){return mt?Promise.resolve():J($)},getStep(kt){if(mt)throw oi();if(B($))return null;let Ut=$.steps.get(kt);return Ut&&M.stepHits++,Ut||null},putStep(kt,Ut){if(mt||B($)||!x($))return!1;let k=$.steps.get(kt);$.steps.set(kt,Ut);let St=Zh(T($)).bytes;return St>=t?(k?$.steps.set(kt,k):$.steps.delete(kt),!1):($.bytes=St,$.dirty=!0,E($),x($))}}))},kt=>{Pt(),At||(At=!0,dt(kt))})})}function O(P){let W=u.get(P);W&&j(W);let Z=l.get(P);Z&&(Z.controller.abort(),S(Z)),L("delete",P),I()}function q(){for(let P of[...u.values()])j(P);for(let P of[...l.values()])P.controller.abort(),S(P);L("clear"),I()}function N(){return et(!1),{...M,...y(),maxBytes:t,months:e,fifo:!0,pending:u.size,pendingWrites:m,persistent:{configured:!!c,lastWrite:_},entries:[...l.values()].map(P=>({key:P.key,users:P.users,createdAt:P.createdAt,expiresAt:P.expiresAt,order:P.order,persisted:P.persisted,steps:P.steps.size,bytes:P.bytes}))}}return{acquire:U,invalidate:O,clear:q,sweep:et,stats:N}}var je=.0254,_l=typeof document<"u"&&document.currentScript?new URL(".",document.currentScript.src).href:"",bs="physical-stack-lazy-persist-20261020-v2",Qh=qh({schema:bs}),Ii=Jh({store:Qh}),gl=new WeakMap,M_=0;function Kh(n,t){return typeof t=="string"&&t?bs+":"+t:(gl.has(n)||gl.set(n,"session-"+ ++M_),bs+":"+gl.get(n))}function S_(n){Ii.invalidate(bs+":"+n),Ii.invalidate(bs+":"+n+":standalone-outline-v2")}function b_(){Ii.clear()}function T_(){return Ii.stats()}function E_(){return Qh.stats()}function w_(){Ii.sweep()}function js(){return new DOMException("\u5DF2\u53D6\u6D88\u4E09\u7EF4\u89C6\u56FE","AbortError")}function Xn(n){if(n!=null&&n.aborted)throw js()}function $h(n,t){return t?(Xn(t),new Promise((e,i)=>{let r=()=>i(js());t.addEventListener("abort",r,{once:!0}),Promise.resolve(n).then(e,i).finally(()=>t.removeEventListener("abort",r))})):n}function ai(n,t=0){let e=Number(n);return Number.isFinite(e)?e:t}function cn(n,t=0){if(n==null||n==="")return t;if(typeof n=="number")return Number.isFinite(n)?n:t;let e=String(n).trim(),i=parseFloat(e);return Number.isFinite(i)?/mm$/i.test(e)?i/je:/cm$/i.test(e)?i*10/je:/(?:inch|in)$/i.test(e)?i*1e3:i:t}var Ss=n=>(n==null?void 0:n.fields)||n||{},A_=(n,t)=>new bt((ai(n.x)-t.x)*je,(ai(n.y)-t.y)*je);function P_(n){let t=[];for(let e=0;e<2e4&&n["VX"+e]!==void 0;e++)t.push({x:cn(n["VX"+e]),y:cn(n["VY"+e])});return t}function C_(n,t){let e=new bi(n.map(i=>A_(i,t)));return e.autoClose=!0,e}function I_(n){return Array.isArray(n)&&n.length>=3&&n.every(t=>Number.isFinite(t.x)&&Number.isFinite(t.y))}function R_(n,t="#8a8a8e"){let e=Number(n);return Number.isFinite(e)?new ie((e&255)/255,(e>>8&255)/255,(e>>16&255)/255):new ie(t)}function cy(n){if(Number.isFinite(n.thicknessMil)&&n.thicknessMil>0)return{mm:n.thicknessMil*je,source:"stored"};let t=n.boardFields||{},i=Object.keys(t).filter(r=>/^V9_STACK_LAYER\d+_(COPTHICK|DIELHEIGHT)$/.test(r)).reduce((r,o)=>r+Math.max(0,cn(t[o])),0);return i>0&&i<2e3?{mm:i*je,source:"V9-stack"}:{mm:1.6,source:"display-default"}}function tu(n,t){return new si({color:n,roughness:.67,metalness:.18,side:We,...t})}function L_(n,t,e,i){return Bh(n,t,e,i)}function D_(n,t,e,i){let r=Ss(n),o=n.rotation3d||{},c=n.position||{x:cn(r["MODEL.2D.X"]),y:cn(r["MODEL.2D.Y"])},l=cn(r["MODEL.3D.DZ"],cn(n.standoffMil))*je,u=ai(r.BODYPROJECTION)===1,f=new ve().makeRotationFromEuler(new cs(ai(o.x??r["MODEL.3D.ROTX"])*Math.PI/180,ai(o.y??r["MODEL.3D.ROTY"])*Math.PI/180,(ai(o.z??r["MODEL.3D.ROTZ"])+ai(n.rotation2d??r["MODEL.2D.ROTATION"]))*Math.PI/180,"ZYX"));return u&&f.premultiply(new ve().makeScale(1,1,-1)),f.setPosition((c.x-e.x)*je,(c.y-e.y)*je,u?-i-l:l),f}function N_(n,t,e,i,r){for(let o of n.bodies||[]){let c=Ss(o),l=String(c["MODEL.MODELTYPE"]??"0");if(l==="1")continue;if(l!=="0"&&l!=="2"){r.unsupportedNativeBodies=(r.unsupportedNativeBodies||0)+1;continue}let u=ai(c.BODYPROJECTION)===1,f=cn(c["MODEL.EXTRUDED.MINZ"],o.standoffMil??0)*je,p=cn(c["MODEL.EXTRUDED.MAXZ"],o.heightMil??0)*je,m;if(l==="2"){let M=cn(c["MODEL.CYLINDER.RADIUS"])*je,T=cn(c["MODEL.CYLINDER.HEIGHT"])*je;if(!(M>0&&T>0))continue;m=new ao(M,M,T,24,1),m.rotateX(Math.PI/2);let y=o.position||{x:cn(c["MODEL.2D.X"]),y:cn(c["MODEL.2D.Y"])};m.translate((y.x-i.origin.x)*je,(y.y-i.origin.y)*je,u?-i.thickness-f-T/2:f+T/2)}else{let M=o.outline||P_(c);if(!I_(M)||!(p>f))continue;m=new fs(C_(M,i.origin),{depth:p-f,bevelEnabled:!1,curveSegments:10,steps:1}),m.translate(0,0,f),u&&(m.scale(1,1,-1),m.translate(0,0,-i.thickness))}let _=tu(R_(c.BODYCOLOR3D),{roughness:.6,metalness:l==="2"?.55:.1}),v=new Ae(m,_);v.userData.layer=c.LAYER||"__COMPONENTS__",v.userData.bodyIndex=o.index,t.add(v),e.push(m,_),r.nativeBodies++}}function jh(n){if(!n.length)return{samples:0,p50:null,p95:null,max:null};let t=[...n].sort((e,i)=>e-i);return{samples:t.length,p50:t[Math.floor((t.length-1)*.5)],p95:t[Math.floor((t.length-1)*.95)],max:t[t.length-1]}}function O_(n=360){let t=0,e=null,i=!1,r=[],o=[],c=[],l=(u,f)=>{u.push(f),u.length>n&&u.shift()};return{record(u,f,p){t++;let m=i&&e!==null?u-e:null;l(o,f),m!==null&&l(r,m),l(c,{seq:t,time:u,dt:m,cpuMs:f}),e=u,i=p},reset(){t=0,e=null,i=!1,r.length=0,o.length=0,c.length=0},snapshot(){return{targetFps:120,targetFrameMs:1e3/120,renderedFrames:t,windowLimit:n,frameSamples:c.map(u=>({...u})),frameIntervalMs:jh(r),cpuSubmitMs:jh(o),gpuMs:null,gpuMeasurement:"unavailable-no-timer-query",measurement:"Actual renderer.render calls; intervals include continuous rendering only. CPU submission is not GPU completion or display FPS."}}}}function yl(n,t){Xn(t);let e=new Worker(new URL("cad-step-worker.js",n)),i=0,r=null,o=!1;e.onmessage=u=>{if(!r||u.data.id!==r.id)return;let f=r;r=null,clearTimeout(f.timer),u.data.ok?f.resolve(u.data):f.reject(new Error(u.data.error||"STEP \u8BFB\u53D6\u5931\u8D25"))},e.onerror=u=>{r&&(clearTimeout(r.timer),r.reject(new Error(u.message||"STEP \u5DE5\u4F5C\u7EBF\u7A0B\u4E0D\u53EF\u7528")),r=null)};function c(){o||(o=!0,t==null||t.removeEventListener("abort",c),e.terminate(),r&&(clearTimeout(r.timer),r.reject(js()),r=null))}t==null||t.addEventListener("abort",c,{once:!0});function l(u,f,p,m){return Xn(t),o?Promise.reject(js()):new Promise((_,v)=>{r={id:++i,resolve:_,reject:v,timer:setTimeout(()=>{r&&(r=null,c(),v(new Error(m)))},p)};try{e.postMessage({id:i,...u},f||[])}catch(M){clearTimeout(r.timer),r=null,v(M)}})}return{load(u,f={}){let p=f.standalone===!0,_=f.transfer===!0&&u.byteOffset===0&&u.byteLength===u.buffer.byteLength?u:u.slice();return l({bytes:_,format:f.format||"step",type:p?"model":void 0},[_.buffer],p?12e4:45e3,"\u4E09\u7EF4\u6A21\u578B\u8BFB\u53D6\u8D85\u65F6\uFF0C\u5DF2\u505C\u6B62\u6B64\u6A21\u578B")},board(u){return l({type:"board",source:u},[],9e4,"PCB \u7269\u7406\u51E0\u4F55\u8BFB\u53D6\u8D85\u65F6\uFF0C\u5DF2\u505C\u6B62\u540E\u53F0\u8BA1\u7B97")},dispose:c}}function U_(n){let t=String((n==null?void 0:n.format)||String((n==null?void 0:n.name)||"").split(".").pop()).toLowerCase(),e=t==="stp"?"step":t==="igs"?"iges":t;if(!["stl","step","iges"].includes(e))throw new Error("\u6682\u4E0D\u652F\u6301\u6B64\u4E09\u7EF4\u6A21\u578B\u683C\u5F0F");return e}function eu(n,t={}){if(Xn(t.signal),(n==null?void 0:n.kind)==="model3d"){let e=U_(n),i=n.bytes;return!(i instanceof Uint8Array)||!i.length||i.length>64*1024*1024?Promise.reject(new Error("\u4E09\u7EF4\u6A21\u578B\u5927\u5C0F\u65E0\u6548\uFF0C\u5355\u6587\u4EF6\u6700\u591A64MiB")):Ii.acquire(Kh(n,t.cacheKey)+":standalone-outline-v2",async({signal:r})=>{let o=yl(_l,r),c=performance.now();try{let l=await o.load(i,{format:e,standalone:!0});return Xn(r),{kind:"model3d",format:e,geometry:l,preparationMs:performance.now()-c}}finally{o.dispose()}},{signal:t.signal,persistent:typeof t.cacheKey=="string"&&!!t.cacheKey})}return!n||n.kind!=="pcb"?Promise.reject(new Error("\u4E09\u7EF4\u89C6\u56FE\u9002\u7528\u4E8E PCB \u6216\u4E09\u7EF4\u6A21\u578B\u6587\u4EF6")):Ii.acquire(Kh(n,t.cacheKey),async({signal:e})=>{let i=globalThis.PowerTestCad;if(typeof(i==null?void 0:i.get3DBoardSource)!="function")throw new Error("\u4E09\u7EF4\u6570\u636E\u7EC4\u4EF6\u7248\u672C\u4E0D\u4E00\u81F4\uFF0C\u8BF7\u66F4\u65B0\u5E94\u7528");let r=performance.now(),o=await i.get3DBoardSource(n,{signal:e});Xn(e);let c={};for(let u of["units","outline","cutouts","thicknessMil","boardFields","pads","vias","tracks","arcs","fills","regions","polygons","bodies"])c[u]=o[u];let l=yl(_l,e);try{let u=await l.board(c);return Xn(e),{source:{units:o.units,models:o.models||[],bodies:o.bodies||[],warnings:o.warnings||[]},board:u.board,preparationMs:performance.now()-r}}finally{l.dispose()}},{signal:t.signal,persistent:typeof t.cacheKey=="string"&&!!t.cacheKey})}function F_(n){let t=new vn,e=[],i={nativeBodies:0},r=L_(n,t,e,i);N_(n,t,e,r,i);let o=t.children.filter(c=>c.isMesh).map(c=>{var f;let l=c.geometry,u=c.material;return l.computeBoundingBox(),l.computeBoundingSphere(),{attributes:Object.fromEntries(Object.entries(l.attributes).map(([p,m])=>[p,{array:m.array,itemSize:m.itemSize,normalized:m.normalized}])),index:((f=l.index)==null?void 0:f.array)||null,boundingBox:{min:l.boundingBox.min.toArray(),max:l.boundingBox.max.toArray()},boundingSphere:{center:l.boundingSphere.center.toArray(),radius:l.boundingSphere.radius},material:{color:u.color.toArray(),roughness:u.roughness,metalness:u.metalness,side:u.side,vertexColors:u.vertexColors,flatShading:u.flatShading,opacity:u.opacity,transparent:u.transparent,depthWrite:u.depthWrite},userData:c.userData,matrix:c.matrix.toArray()}});return e.forEach(c=>{var l;return(l=c.dispose)==null?void 0:l.call(c)}),{meshes:o,info:{origin:r.origin,thickness:r.thickness},stats:i}}function nu(n){n.userData.overlappingPrimitiveCoverage&&(n.onBeforeRender=t=>{n.material.stencilWrite&&t.clearStencil()})}function B_(n,t,e){for(let i of n.meshes){let r=new Ie;for(let[l,u]of Object.entries(i.attributes))r.setAttribute(l,new we(u.array,u.itemSize,u.normalized));i.index&&r.setIndex(new we(i.index,1)),r.boundingBox=new sn(new Y(...i.boundingBox.min),new Y(...i.boundingBox.max)),r.boundingSphere=new ni(new Y(...i.boundingSphere.center),i.boundingSphere.radius);let o=new si({...i.material,color:new ie().fromArray(i.material.color)}),c=new Ae(r,o);c.userData=i.userData,c.applyMatrix4(new ve().fromArray(i.matrix)),nu(c),t.add(c),e.push(r,o)}}function iu(n,t){let e=new Ie;e.setAttribute("position",new we(n.position,3)),e.setIndex(new we(n.index,1)),n.normal?e.setAttribute("normal",new we(n.normal,3)):e.computeVertexNormals(),n.vertexColors&&e.setAttribute("color",new we(n.vertexColors,3));let i=n.color?new ie(...n.color):new ie("#96969c"),r=tu(i,{vertexColors:!!n.vertexColors,roughness:.48,metalness:.22});return t.push(e,r),{geometry:e,material:r}}function z_(n,t,e,i){var f;let r=0;for(let p of n.meshes){let{geometry:m,material:_}=iu(p,e),v=new Ae(m,_);if(v.name=p.name||"",_.roughness=.36,_.metalness=.02,t.add(v),(f=p.edgePosition)!=null&&f.length){_.polygonOffset=!0,_.polygonOffsetFactor=1,_.polygonOffsetUnits=1;let M=new Ie;M.setAttribute("position",new we(p.edgePosition,3));let T=(_.color.r+_.color.g+_.color.b)/3<.12,y=new Mi({color:T?"#7b8490":"#263442",transparent:!0,opacity:T?.7:.35,depthWrite:!1}),x=new eo(M,y);x.userData.modelOutline=!0,t.add(x),e.push(M,y),r+=p.edgePosition.length/6}}let o=new sn().setFromObject(t),c=o.getSize(new Y).length(),l=o.getCenter(new Y);if(o.isEmpty()||!Number.isFinite(c)||!(c>0))throw new Error("\u6A21\u578B\u6CA1\u6709\u53EF\u663E\u793A\u7684\u4E09\u7EF4\u8303\u56F4");let u=50/c;t.scale.setScalar(u),t.position.copy(l).multiplyScalar(-u),Object.assign(i,{standaloneRevision:"formats-20261022-v2",format:n.stats.format,sourceUnits:n.stats.units||"source-unit",encoding:n.stats.encoding||null,degenerateTriangles:n.stats.degenerateTriangles||0,modelMeshCount:n.stats.meshCount,modelVertices:n.stats.vertices,modelTriangles:n.stats.triangles,modelBounds:{min:o.min.toArray(),max:o.max.toArray()},displayScale:u,outlineSegments:r,outlineMode:n.stats.outlineMode||"none"})}function k_(n,t=15e4){if(n.reduce((r,o)=>r+o.index.length/3,0)>t)return{mode:"omitted-complexity",segments:0};let i=0;for(let r of n){let o=new Ie;o.setAttribute("position",new we(r.position,3)),o.setIndex(new we(r.index,1));let c=new lo(o,25);r.edgePosition=c.attributes.position.array,i+=r.edgePosition.length/6,c.dispose(),o.dispose()}return{mode:"crease-edges-worker",segments:i}}function V_(n,{fov:t,aspect:e,direction:i,up:r=new Y(0,0,1),frame:o=.82}){if(n.isEmpty()||!Number.isFinite(e)||e<=0||!Number.isFinite(t)||t<=0||t>=179)throw new Error("\u4E09\u7EF4\u53D6\u666F\u8303\u56F4\u65E0\u6548");let c=n.getCenter(new Y),l=new ve().lookAt(i,new Y,r),u=new Y().setFromMatrixColumn(l,0),f=new Y().setFromMatrixColumn(l,1),p=new Y().setFromMatrixColumn(l,2),m=Math.tan(t*Math.PI/360),_=m*e,v=0;for(let M=0;M<8;M++){let T=new Y(M&1?n.max.x:n.min.x,M&2?n.max.y:n.min.y,M&4?n.max.z:n.min.z).sub(c),y=T.dot(p);v=Math.max(v,y+Math.abs(T.dot(u))/(_*o),y+Math.abs(T.dot(f))/(m*o))}return v=Math.max(v,n.getSize(new Y).length()*.001,.01),{center:c,distance:v,position:c.clone().addScaledVector(p,v),frame:o,method:"eight-corner-perspective"}}function H_(n,t,e,i,r,o,c,l=!0){let u=c==null?void 0:c.get(e);u||(u=e.meshes.map(p=>iu(p,r)),c==null||c.set(e,u));let f=0;for(let p of n.bodies||[]){if(p.modelIndex!==t.index)continue;let m=D_(p,n,o.origin,o.thickness),_=Ss(p).LAYER||"__COMPONENTS__";for(let v of u){let M=v.material.clone();r.push(M);let T=new Ae(v.geometry,M);T.applyMatrix4(m),T.userData.layer=_,T.userData.bodyIndex=p.index,T.userData.embeddedStep=!0,T.visible=l,i.add(T)}f++}return f}function G_(n,t,e=24){if(t.isEmpty())return null;n.updateMatrixWorld();let i=n.matrixWorldInverse.elements,r=t.min,o=t.max,c=1/0,l=-1/0;for(let T=0;T<8;T++){let y=T&1?o.x:r.x,x=T&2?o.y:r.y,L=T&4?o.z:r.z,S=-(i[2]*y+i[6]*x+i[10]*L+i[14]);c=Math.min(c,S),l=Math.max(l,S)}let u=Math.hypot(o.x-r.x,o.y-r.y,o.z-r.z),f=Math.max(.01,u*.015),p=Math.max(1e-4,u*1e-6),m=Math.max(p,c-f),_=Math.max(m*1.01,l+f),v=Number.isFinite(e)&&e>0?e:24,M=_*(_-m)/(m*(2**v-1));return{near:m,far:_,depthBits:v,minSceneDepthMm:c,maxSceneDepthMm:l,safetyMarginMm:f,worstDepthStepMm:M,mode:c>f?"bounded-scene":"eye-intersects-scene-bounds"}}function X_(n,t){if(t){n.add(new Ys("#ffffff","#697381",2.4));let e=new ps("#fffaf1",3);e.position.set(-40,-70,110);let i=new ps("#d3e2ff",1.5);i.position.set(60,70,45),n.add(e,i);return}n.add(new Ys("#ffffff","#d7d7d7",2));for(let e of[1,-1]){let i=new ps("#ffffff",2.8);i.position.set(-40,-55,e*110),n.add(i)}}async function W_(n,t={}){var St,ct,vt,ht,zt,It,R,A,Q;if(!n||typeof n.appendChild!="function")throw new Error("\u4E09\u7EF4\u89C6\u56FE\u5BB9\u5668\u65E0\u6548");let e=t.signal;Xn(e);let i=t.model;if(!i||!["pcb","model3d"].includes(i.kind))throw new Error("\u4E09\u7EF4\u89C6\u56FE\u9002\u7528\u4E8E PCB \u6216\u4E09\u7EF4\u6A21\u578B\u6587\u4EF6");let r=i.kind==="model3d",o=[],c={version:"occt-0.0.23-three-r161",rendererRevision:"20261020-performance-rollback",nativeBodies:0,stepModels:0,stepInstances:0,stepMeshes:0,stepTriangles:0,cacheHits:0,warnings:[],modelResults:[]},l=performance.now(),u=!1,f,p,m,_=null,v,M=0,T=0,y,x,L,S,I=null,H=!0,F="iso",B=null,et=!1,ft=O_(),E=Math.min(window.devicePixelRatio||1,2),w,J=new sn,j=!0,U=24,O=null,q=Xh(),N=new Set;c.componentModelsVisible=r?null:!0;function P(st){var at;c.warnings.includes(st)||(c.warnings.push(st),(at=t.onWarning)==null||at.call(t,st))}function W(){u||(u=!0,e==null||e.removeEventListener("abort",Z),M&&cancelAnimationFrame(M),m==null||m.abort(),_==null||_.release(),_=null,v==null||v.disconnect(),w==null||w.dispose(),p==null||p.dispose(),o.forEach(st=>{var at;return(at=st.dispose)==null?void 0:at.call(st)}),f&&(f.dispose(),f.forceContextLoss(),f.domElement.remove()),n.classList.remove("cad-3d-ready"))}function Z(){W()}e==null||e.addEventListener("abort",Z,{once:!0});function K(){if(Xn(e),u)throw js()}function $(){u||M||(T=18,M=requestAnimationFrame(mt))}function Tt(){u||M||(T=1,M=requestAnimationFrame(mt))}function nt(st){if(q.visible)return st.setFromObject(L);st.makeEmpty(),L.updateMatrixWorld();for(let at of L.children)at.visible&&st.expandByObject(at);return st}function dt(){j&&(nt(J),j=!1),O=G_(S,J,U),O&&(S.near!==O.near||S.far!==O.far)&&(S.near=O.near,S.far=O.far,S.updateProjectionMatrix())}function mt(st){if(M=0,u)return;let at=performance.now();if(I){let _t=Math.min(1,(at-I.start)/260),Ct=1-Math.pow(1-_t,3);S.position.lerpVectors(I.from,I.to,Ct),p.target.lerpVectors(I.targetFrom,I.targetTo,Ct),_t>=1&&(I=null)}let ut=p.update();dt(),f.render(x,S),w==null||w.update();let Lt=!!(I||ut||--T>0);ft.record(st,performance.now()-at,Lt),Lt&&!M&&(M=requestAnimationFrame(mt))}function At(){if(!f||u)return;E=Math.min(window.devicePixelRatio||1,2),f.setPixelRatio(E);let st=Math.max(1,n.clientWidth),at=Math.max(1,n.clientHeight);f.setSize(st,at,!1),S.aspect=st/at,S.updateProjectionMatrix(),H&&Pt(F,!1),$()}function Pt(st=F,at=!0){if(!L||u)return;F=["iso","top","bottom","front"].includes(st)?st:"iso",H=!0;let ut=nt(new sn),Lt=ut.getCenter(new Y),_t=ut.getSize(new Y),Ct=Math.max(_t.x,_t.y,_t.z,1);J.copy(ut),j=!1;let Vt={top:new Y(0,0,1),bottom:new Y(0,0,-1),front:new Y(0,-1,.28),iso:new Y(.85,-1,.82)}[F],qt=r?V_(ut,{fov:S.fov,aspect:S.aspect,direction:Vt,up:S.up}):null,gt=qt?qt.distance:Ct/(2*Math.tan(S.fov*Math.PI/360))*1.35/Math.min(S.aspect,1),te=qt?qt.position:Lt.clone().add(Vt.normalize().multiplyScalar(gt));p.minDistance=Ct/200,p.maxDistance=gt*8,at&&!matchMedia("(prefers-reduced-motion: reduce)").matches?I={start:performance.now(),from:S.position.clone(),to:te,targetFrom:p.target.clone(),targetTo:Lt}:(I=null,S.position.copy(te),p.target.copy(Lt)),$()}function wt(){H=!1,I=null,$()}function kt(st){if(K(),!(r||!q.setVisible(!!st))){c.componentModelsVisible=q.visible;for(let at of L.children)(at.userData.embeddedStep||N.has(at.userData.bodyIndex))&&(at.visible=q.visible);w==null||w.refreshMeshes(),j=!0,$()}}function Ut(){let st=In(B);L.traverse(at=>{var Lt;if(!at.isMesh)return;let ut=!B||In(at.userData.layer)===st||!!((Lt=at.userData.focusLayers)!=null&&Lt.includes(st));for(let _t of Array.isArray(at.material)?at.material:[at.material]){let Ct=!ut,Vt=_t.transparent!==Ct;_t.transparent=Ct,_t.opacity=ut?1:at.userData.layer==="__BOARD__"?.09:.12,_t.depthWrite=ut,_t.forceSinglePass=Ct&&!!at.userData.overlappingPrimitiveCoverage,_t.stencilWrite=Ct&&!!at.userData.overlappingPrimitiveCoverage,_t.stencilWrite&&(_t.stencilFunc=mh,_t.stencilRef=1,_t.stencilFuncMask=255,_t.stencilWriteMask=255,_t.stencilFail=zn,_t.stencilZFail=zn,_t.stencilZPass=ph),Vt&&(_t.needsUpdate=!0)}nu(at)})}let k={fit:()=>Pt(F),fitIfUntouched:()=>{H&&Pt(F)},setView:st=>Pt(st),resize:At,dispose:W,setComponentModelsVisible:kt,getStats:()=>({...c,render:f?{...f.info.render}:null,performance:{...ft.snapshot(),pixelRatio:(f==null?void 0:f.getPixelRatio())??null,staticPixelRatio:E,interactionPixelRatio:E,renderSize:f?f.getDrawingBufferSize(new bt).toArray():null,viewport:[n.clientWidth,n.clientHeight],drawCalls:(f==null?void 0:f.info.render.calls)??null,triangles:(f==null?void 0:f.info.render.triangles)??null},coverageStencil:{available:et,requiredForComplexLayerDimming:!!(L!=null&&L.children.some(st=>st.userData.overlappingPrimitiveCoverage))},camera:S?{position:S.position.toArray(),target:p.target.toArray(),aspect:S.aspect,autoFramed:H,preset:F,near:S.near,far:S.far,worldBounds:{min:J.min.toArray(),max:J.max.toArray()},depthBudget:O?{...O}:null}:null,layerFocus:B}),resetPerformanceStats(){ft.reset()},setLayerFocus(st){if(K(),r)return;let at=In(st);if(st&&!et&&L.children.some(ut=>ut.userData.overlappingPrimitiveCoverage&&In(ut.userData.layer)!==at))throw new Error("\u5F53\u524D\u56FE\u5F62\u73AF\u5883\u7F3A\u5C11\u6A21\u677F\u7F13\u51B2\uFF0C\u65E0\u6CD5\u51C6\u786E\u5408\u6210\u590D\u6742\u94DC\u5C42\u9AD8\u4EAE");B=st||null,Ut(),$()}};try{(St=t.onProgress)==null||St.call(t,{phase:"geometry",done:0,total:1}),_=await eu(i,{cacheKey:t.cacheKey,signal:e}),K();let st=_.value;y=st.source,c.boardCacheStatus=_.status,c.boardPreparationMs=st.preparationMs,x=new Qr,x.background=new ie("#e9eaed"),X_(x,r),L=new vn,x.add(L);let at=performance.now();r?z_(st.geometry,L,o,c):(B_(st.board,L,o),Object.assign(c,st.board.stats)),c.kind=i.kind,c.physicalGeometryExecution=/^(hit|disk-hit)$/.test(_.status)?"cpu-cache":"worker",c.mainMeshRebuildMs=performance.now()-at;let ut=r?null:st.board.info;for(let Dt of((ct=c.physicalLayers)==null?void 0:ct.warnings)||[])P(Dt);c.unsupportedNativeBodies&&P(c.unsupportedNativeBodies+" \u4E2A\u539F\u751F\u5B9E\u4F53\u7C7B\u578B\u6682\u672A\u652F\u6301\uFF0C\u4FDD\u7559\u5B9E\u9645\u677F\u5C42"),f=new ks({antialias:!0,alpha:!1,stencil:!0,powerPreference:"high-performance"});let Lt=f.getContext();if(et=((vt=Lt.getContextAttributes())==null?void 0:vt.stencil)===!0,U=Lt.getParameter(Lt.DEPTH_BITS)||24,f.setPixelRatio(E),f.outputColorSpace=De,f.domElement.style.cssText="display:block;width:100%;height:100%;touch-action:none;",f.domElement.setAttribute("aria-label",r?"\u4E09\u7EF4\u6A21\u578B\u89C6\u56FE":"PCB \u4E09\u7EF4\u89C6\u56FE"),n.appendChild(f.domElement),S=new $e(38,1,.01,2e3),S.up.set(0,0,1),p=new Mo(S,f.domElement),p.enableDamping=!0,p.dampingFactor=.12,p.screenSpacePanning=!0,p.addEventListener("change",$),p.addEventListener("start",wt),v=new ResizeObserver(At),v.observe(n),At(),Pt("iso",!1),n.classList.add("cad-3d-ready"),c.firstGeometryMs=performance.now()-l,r){for(let Dt of st.geometry.stats.warnings||[])P(Dt);return _.flush(),c.readyMs=performance.now()-l,(ht=t.onProgress)==null||ht.call(t,{phase:"ready",done:1,total:1}),K(),k}for(let Dt of y.bodies||[])Number.isInteger(Dt.componentIndex)&&Dt.componentIndex>=0&&N.add(Dt.index);c.selectedComponent=null,(zt=i.components)!=null&&zt.length&&(w=Gh({container:n,canvas:f.domElement,scene:x,group:L,camera:S,components:i.components,bodies:y.bodies||[],info:ut,onChange(){c.selectedComponent=w.getSelected(),$()}})),(It=t.onViewportReady)==null||It.call(t,k),K();let _t=new Set((y.bodies||[]).map(Dt=>Dt.modelIndex)),Ct=(y.models||[]).filter(Dt=>_t.has(Dt.index)).slice(0,48);(y.models||[]).length>48&&P("\u6A21\u578B\u6570\u91CF\u8F83\u591A\uFF0C\u4E09\u7EF4\u89C6\u56FE\u663E\u793A\u524D 48 \u4EFD\u5D4C\u5165\u6A21\u578B");let Vt=q.activeTime(),qt=new WeakMap,gt=(Dt,V)=>{var yt;return(yt=t.onProgress)==null?void 0:yt.call(t,{phase:"models",done:Dt,total:V})};Ct.length&&gt(0,Ct.length),m=new AbortController;let{signal:te}=m;c.duplicateStepHits=0;let{done:ee,timedOut:$t}=await Wh(Ct,{guard:K,getTimeRemaining:()=>12e4-(q.activeTime()-l),maxBytes:64*1024*1024,async waitBeforeConversion(){for(;!q.visible;)await $h(q.resume,te)},getCached:Dt=>_.getStep(Dt),setCached:(Dt,V)=>_.putStep(Dt,V),async readBytes(Dt,V){var yt;if(typeof((yt=globalThis.PowerTestCad)==null?void 0:yt.get3DModelBytes)!="function")throw new Error("\u4E09\u7EF4\u6A21\u578B\u7EC4\u4EF6\u7248\u672C\u4E0D\u4E00\u81F4\uFF0C\u8BF7\u66F4\u65B0\u5E94\u7528");return globalThis.PowerTestCad.get3DModelBytes(i,Dt.index,{signal:te,maximumOutputSize:V})},createWorker(){let Dt=yl(_l,te);return{load:(V,yt)=>Dt.load(V,{transfer:yt}),dispose:Dt.dispose}},onModel(Dt,V,yt){yt==="cached"&&c.cacheHits++,yt==="identical"&&c.duplicateStepHits++;let Nt=H_(y,Dt,V,L,o,ut,qt,q.visible);w==null||w.refreshMeshes(),j=!0,c.firstStepMs??=performance.now()-l,c.stepModels++,c.stepInstances+=Nt,c.stepMeshes+=V.stats.meshCount,c.stepTriangles+=V.stats.triangles,c.modelResults.push({index:Dt.index,name:Ss(Dt).NAME||"",instances:Nt,...V.stats,...yt==="identical"?{reused:!0,tessellationMs:0}:{}}),Tt()},onError(Dt,V){P((Ss(Dt).NAME||"3D \u6A21\u578B")+"\uFF1A"+V.message),c.modelResults.push({index:Dt.index,error:V.message})},onProgress:gt});K(),m=null,c.stepLoadMs=q.activeTime()-Vt,$t&&P("\u4E09\u7EF4\u52A0\u8F7D\u65F6\u95F4\u8F83\u957F\uFF0C\u5DF2\u4FDD\u7559\u52A0\u8F7D\u5B8C\u6210\u7684\u6A21\u578B");let Gt=(y.bodies||[]).filter(Dt=>String(Ss(Dt)["MODEL.MODELTYPE"])==="1"&&!Number.isInteger(Dt.modelIndex));Gt.length&&P(Gt.length+" \u4E2A\u5143\u4EF6\u7F3A\u5C11\u5D4C\u5165 3D \u6A21\u578B\uFF0C\u4FDD\u7559\u5B9E\u9645\u710A\u76D8\u4E0E\u677F\u5C42");let Ft=_.flush();return j=!0,Ut(),$(),(R=t.onProgress)==null||R.call(t,{phase:"cache"}),await $h(Ft,e),K(),c.readyMs=performance.now()-l,(A=t.onProgress)==null||A.call(t,{phase:"ready",done:ee,total:Ct.length}),K(),k}catch(st){throw W(),(Q=t.onError)==null||Q.call(t,st),st}}typeof globalThis<"u"&&(globalThis.PowerTestCad3D=Object.freeze({create:W_,prepare:eu,computeBoard:F_,computeModelEdges:k_,invalidateCache:S_,clearCache:b_,getCacheStats:T_,getPersistentCacheStats:E_,sweepCache:w_,cacheRevision:bs,version:"occt-0.0.23-three-r161"}));})();
/*! Bundled license information:

three/build/three.module.js:
  (**
   * @license
   * Copyright 2010-2023 Three.js Authors
   * SPDX-License-Identifier: MIT
   *)
*/
