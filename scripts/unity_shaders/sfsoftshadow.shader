Shader "Sprites/SFSoftShadow" {
	Properties {
		_MainTex ("Base (RGB)", 2D) = "white" {}
		_Tint ("Tint and Transparency", Vector) = (1,1,1,1)
		_SoftHardMix ("Unshadowed/Shadowed Mix", Range(0, 1)) = 0
		_AmbientOnlyMix ("Lit/Ambient Mix", Range(0, 1)) = 0
		_Glow ("Self Illumination", Vector) = (0,0,0,0)
		[MaterialToggle] PixelSnap ("Pixel snap", Float) = 0
	}
	SubShader {
		Tags { "Queue"="Transparent" "IgnoreProjector"="True" "RenderType"="Transparent" "PreviewType"="Plane" "CanUseSpriteAtlas"="True" }
		Cull Off
		Lighting Off
		ZWrite Off
		Blend SrcAlpha OneMinusSrcAlpha

		Pass {
			CGPROGRAM
			#pragma vertex vert
			#pragma fragment frag
			#pragma multi_compile _ PIXELSNAP_ON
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
			float4 _Tint;
			float _SoftHardMix;
			float _AmbientOnlyMix;
			float4 _Glow;
			float PixelSnap;

			v2f vert (appdata_t IN) {
				v2f OUT;
				OUT.vertex = UnityObjectToClipPos(IN.vertex);
				OUT.texcoord = TRANSFORM_TEX(IN.texcoord, _MainTex);
				OUT.color = IN.color * _Tint;
				#ifdef PIXELSNAP_ON
				OUT.vertex = UnityPixelSnap(OUT.vertex);
				#endif
				return OUT;
			}

			fixed4 frag (v2f IN) : SV_Target {
				fixed4 c = tex2D(_MainTex, IN.texcoord) * IN.color;
				c.rgb += _Glow.rgb * _Glow.a;
				c.rgb *= lerp(1.0, 0.5, _SoftHardMix);
				c.rgb *= lerp(1.0, 0.75, _AmbientOnlyMix);
				return c;
			}
			ENDCG
		}
	}
}
