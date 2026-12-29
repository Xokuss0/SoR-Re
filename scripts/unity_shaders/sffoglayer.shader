Shader "Hidden/SFSoftShadows/FogLayer" {
	Properties {
		_FogColor ("Fog color and alpha.", Vector) = (1,1,1,0)
		_Scatter ("Light scattering color (RGB), Hard/soft mix (A)", Vector) = (1,1,1,0.15)
	}
	SubShader {
		Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" }
		Cull Off
		ZWrite Off
		ZTest Always
		Blend SrcAlpha OneMinusSrcAlpha

		Pass {
			CGPROGRAM
			#pragma vertex vert
			#pragma fragment frag
			#include "UnityCG.cginc"

			struct appdata_t {
				float4 vertex : POSITION;
				float2 texcoord : TEXCOORD0;
				fixed4 color : COLOR;
			};

			struct v2f {
				float4 vertex : SV_POSITION;
				float2 texcoord : TEXCOORD0;
				fixed4 color : COLOR;
			};

			sampler2D _MainTex;
			float4 _MainTex_ST;
			float4 _FogColor;
			float4 _Scatter;

			v2f vert (appdata_t v) {
				v2f o;
				o.vertex = UnityObjectToClipPos(v.vertex);
				o.texcoord = TRANSFORM_TEX(v.texcoord, _MainTex);
				o.color = v.color;
				return o;
			}

			fixed4 frag (v2f i) : SV_Target {
				fixed4 src = tex2D(_MainTex, i.texcoord) * i.color;
				fixed4 c;
				c.rgb = _FogColor.rgb + src.rgb * _Scatter.rgb * _Scatter.a;
				c.a = saturate(_FogColor.a + src.a * _Scatter.a);
				return c;
			}
			ENDCG
		}
	}
}
