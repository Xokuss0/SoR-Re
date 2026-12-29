Shader "Light2D/Unilt Transparent Dual Color" {
	Properties {
		_MainTex ("Base (RGB) Trans (A)", 2D) = "white" {}
		_BlurDistance ("Blur Distance", Float) = 0
	}
	SubShader {
		Tags { "Queue"="Transparent" "IgnoreProjector"="True" "RenderType"="Transparent" }
		Cull Off
		Lighting Off
		ZWrite Off
		Blend SrcAlpha OneMinusSrcAlpha

		Pass {
			CGPROGRAM
			#pragma vertex vert
			#pragma fragment frag
			#include "UnityCG.cginc"

			struct appdata_t {
				float4 vertex : POSITION;
				fixed4 color : COLOR;
				float2 texcoord : TEXCOORD0;
			};

			struct v2f {
				float4 vertex : SV_POSITION;
				fixed4 color : COLOR;
				float2 texcoord : TEXCOORD0;
			};

			sampler2D _MainTex;
			float4 _MainTex_ST;
			float4 _MainTex_TexelSize;
			float _BlurDistance;

			v2f vert (appdata_t v) {
				v2f o;
				o.vertex = UnityObjectToClipPos(v.vertex);
				o.texcoord = TRANSFORM_TEX(v.texcoord, _MainTex);
				o.color = v.color;
				return o;
			}

			fixed4 frag (v2f i) : SV_Target {
				float2 d = _MainTex_TexelSize.xy * _BlurDistance;
				fixed4 c = tex2D(_MainTex, i.texcoord) * 0.4;
				c += tex2D(_MainTex, i.texcoord + float2(d.x, 0)) * 0.15;
				c += tex2D(_MainTex, i.texcoord - float2(d.x, 0)) * 0.15;
				c += tex2D(_MainTex, i.texcoord + float2(0, d.y)) * 0.15;
				c += tex2D(_MainTex, i.texcoord - float2(0, d.y)) * 0.15;
				return c * i.color;
			}
			ENDCG
		}
	}
}
